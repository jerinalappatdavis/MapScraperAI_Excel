import time
import urllib.parse
from playwright.sync_api import sync_playwright


def _first_text(page, selectors):
    for sel in selectors:
        try:
            el = page.query_selector(sel)
            if el:
                txt = el.inner_text().strip()
                if txt:
                    return txt
        except Exception:
            continue
    return None


def _first_attr(page, selectors, attr='href'):
    for sel in selectors:
        try:
            el = page.query_selector(sel)
            if el:
                val = el.get_attribute(attr)
                if val:
                    return val
        except Exception:
            continue
    return None


def scrape(query, headless=True, max_cards=None, slow_millis=300):
    """Generator that drives Playwright and yields event dicts.

    Yields events with types:
      - {'status': 'started', 'query': query}
      - {'status': 'found', 'url': url, 'count': n}
      - {'lead': { ... }}
      - {'status': 'done', 'total': n}
      - {'error': '...'}

    This function runs Chromium locally and requires Playwright browsers installed.
    """
    yield {'status': 'started', 'query': query}
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=headless)
            page = browser.new_page()
            url = "https://www.google.com/maps/search/" + urllib.parse.quote(query)
            page.goto(url, timeout=60000)
            time.sleep(2)

            seen = set()
            urls = []

            # Scroll and collect place links from the page. Google Maps virtualizes results,
            # so keep scrolling and gathering anchors that look like place links.
            for _ in range(60):
                try:
                    anchors = page.query_selector_all('a[href*="/place/"]')
                    for a in anchors:
                        try:
                            href = a.get_attribute('href')
                        except Exception:
                            href = None
                        if not href:
                            continue
                        if href.startswith('/'):
                            href = 'https://www.google.com' + href
                        if '/search/' in href:
                            continue
                        if href not in seen:
                            seen.add(href)
                            urls.append(href)
                            yield {'status': 'found', 'url': href, 'count': len(urls)}
                            if max_cards and len(urls) >= max_cards:
                                break
                    if max_cards and len(urls) >= max_cards:
                        break
                    # scroll viewport to make new cards load
                    try:
                        page.mouse.wheel(0, 3000)
                    except Exception:
                        pass
                    time.sleep(slow_millis/1000.0)
                except Exception as e:
                    yield {'error': f'collect error: {e}'}
                    break

            yield {'status': 'collected', 'total': len(urls)}

            # Visit each place url and extract details directly (avoids relying on virtualized list)
            leads = []
            for idx, u in enumerate(list(urls)):
                try:
                    page.goto(u, timeout=60000)
                    time.sleep(2)
                    # Try several selectors to extract fields (robustness)
                    name = _first_text(page, ["h1", "h1[role='heading']", "div[data-testid='title']"]) or ''
                    address = _first_text(page, ["button[data-item-id='address']", "button[aria-label*='Address']", "div[data-section='address']"]) or ''
                    phone = _first_text(page, ["button[aria-label*='Phone']", "button[data-tooltip*='Call']"]) or ''
                    website = _first_attr(page, ["a[role='link'][data-tooltip*='Website']", "a[href^='http']"], 'href') or ''
                    rating = _first_text(page, ["span[aria-label$='star']", "span[role='img']"]) or ''
                    reviews = _first_text(page, ["button[jsaction*='reviews']", "button[data-testid*='review']"]) or ''
                    category = _first_text(page, ["button[jsaction*='pane.place.actions.category']", "div[role='button'][aria-label*='Category']"]) or ''

                    lead = {
                        'name': name,
                        'address': address,
                        'phone': phone,
                        'website': website,
                        'rating': rating,
                        'reviews': reviews,
                        'category': category,
                        'url': u,
                    }
                    leads.append(lead)
                    yield {'lead': lead}
                except Exception as e:
                    yield {'error': f'visit error for {u}: {e}'}
            yield {'status': 'done', 'total': len(leads)}
            browser.close()
    except Exception as e:
        yield {'error': str(e)}
