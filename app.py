import threading
import queue
import json
import time
import os
from fastapi import FastAPI, Request, BackgroundTasks, HTTPException
from fastapi.responses import StreamingResponse, FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
import uvicorn
from FileRolescraper import scrape
from exporter import export_xlsx
from pathlib import Path
import asyncio

app = FastAPI()
app.mount('/static', StaticFiles(directory='static'), name='static')

# Thread-safe queue for events
event_queue = queue.Queue()
# simple lock to allow one scrape at a time
scrape_lock = threading.Lock()
# store last output file
last_output_file = None


@app.get('/')
async def index():
    index_path = Path('static') / 'index.html'
    if index_path.exists():
        return HTMLResponse(index_path.read_text(encoding='utf-8'))
    return {'status': 'no dashboard found'}


@app.post('/start')
async def start(request: Request):
    data = await request.json()
    query = data.get('query')
    headless = data.get('headless', True)
    max_cards = data.get('max_cards')
    if not query:
        raise HTTPException(status_code=400, detail='query required')
    if not scrape_lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail='Another scrape is running')

    def worker():
        global last_output_file
        rows = []
        try:
            for ev in scrape(query, headless=headless, max_cards=max_cards):
                # push ev to queue
                event_queue.put(ev)
                if 'lead' in ev:
                    lead = ev['lead']
                    # normalize keys for exporter
                    row = {
                        'name': lead.get('name'),
                        'phone': lead.get('phone'),
                        'website': lead.get('website'),
                        'rating': lead.get('rating'),
                        'reviews': lead.get('reviews'),
                        'category': lead.get('category'),
                        'address': lead.get('address'),
                        'url': lead.get('url'),
                        'source_query': query,
                    }
                    rows.append(row)
            # when done, export
            if rows:
                out = export_xlsx(rows)
                last_output_file = out
                event_queue.put({'status': 'file', 'path': out})
        except Exception as e:
            event_queue.put({'error': str(e)})
        finally:
            event_queue.put({'status': 'done'})
            scrape_lock.release()

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    return {'status': 'started'}


@app.get('/events')
async def events():
    async def event_generator():
        while True:
            ev = await asyncio.to_thread(event_queue.get)
            try:
                data = json.dumps(ev)
            except Exception:
                data = json.dumps({'error': 'jsonify failed'})
            yield f"data: {data}\n\n"
            # keep streaming; clients may disconnect
    return StreamingResponse(event_generator(), media_type='text/event-stream')


@app.get('/download')
async def download(file: str = None):
    if not file:
        if not last_output_file:
            raise HTTPException(status_code=404, detail='No file available')
        file = last_output_file
    # Security: ensure file is inside output directory
    out_dir = Path('output').resolve()
    fpath = Path(file).resolve()
    if not str(fpath).startswith(str(out_dir)):
        raise HTTPException(status_code=400, detail='Invalid file')
    if not fpath.exists():
        raise HTTPException(status_code=404, detail='File not found')
    return FileResponse(path=str(fpath), filename=fpath.name, media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')


if __name__ == '__main__':
    uvicorn.run('app:app', host='0.0.0.0', port=8000, reload=False)
