LeadIntake - Google Maps Leads Scraper

Overview
- Small Python utility that uses Google Places Text Search + Place Details to gather leads (name, address, phone, website, rating) and export to Excel.

Setup
1. Create a Python 3.8+ virtualenv and install requirements:

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

2. Copy `config_example.yaml` to `config.yaml` and set your Google API key:

```yaml
api_key: "YOUR_KEY"
```

Usage
- Search a single query and save results:

```bash
python scraper.py --query "plumbers in Manchester" --output plumbers_manchester.xlsx
```

- Provide a file of queries (one per line) and collect combined results:

```bash
python scraper.py --queries-file queries.txt --output results.xlsx
```

Notes
- Requires a valid Google Places API key with Places enabled. API usage may incur billing.
- The script handles pagination and will pause briefly when required by Google.
