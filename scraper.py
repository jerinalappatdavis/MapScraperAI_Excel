"""Simple Google Places scraper that exports results to Excel.

Usage examples in README.
"""
import requests
import time
import pandas as pd
import yaml
import argparse
from pathlib import Path

TEXT_SEARCH_URL = "https://maps.googleapis.com/maps/api/place/textsearch/json"
DETAILS_URL = "https://maps.googleapis.com/maps/api/place/details/json"


def load_config(path="config.yaml"):
    p = Path(path)
    if not p.exists():
        alt = Path("config_example.yaml")
        if alt.exists():
            p = alt
    with open(p, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def text_search(query, api_key, max_results=100):
    results = []
    params = {"query": query, "key": api_key}
    while True:
        resp = requests.get(TEXT_SEARCH_URL, params=params, timeout=30)
        resp.raise_for_status()
        data = resp.json()
        items = data.get("results", [])
        results.extend(items)
        if len(results) >= max_results:
            break
        next_token = data.get("next_page_token")
        if not next_token:
            break
        # next_page_token may take a moment to become valid
        time.sleep(2)
        params = {"pagetoken": next_token, "key": api_key}
    return results


def place_details(place_id, api_key):
    params = {"place_id": place_id, "key": api_key, "fields": "name,formatted_address,formatted_phone_number,website,rating,user_ratings_total,types,geometry"}
    resp = requests.get(DETAILS_URL, params=params, timeout=30)
    resp.raise_for_status()
    data = resp.json().get("result", {})
    return data


def enrich_places(items, api_key):
    enriched = []
    for it in items:
        place_id = it.get("place_id")
        name = it.get("name")
        address = it.get("formatted_address") or it.get("vicinity")
        lat = it.get("geometry", {}).get("location", {}).get("lat")
        lng = it.get("geometry", {}).get("location", {}).get("lng")
        rating = it.get("rating")
        user_ratings_total = it.get("user_ratings_total")
        types = ",".join(it.get("types", []))
        phone = None
        website = None
        try:
            details = place_details(place_id, api_key)
            phone = details.get("formatted_phone_number")
            website = details.get("website")
            # prefer details address if available
            address = details.get("formatted_address") or address
            if details.get("rating"):
                rating = details.get("rating")
            if details.get("user_ratings_total"):
                user_ratings_total = details.get("user_ratings_total")
        except Exception:
            # Don't fail whole run for a single details fetch
            pass
        enriched.append({
            "place_id": place_id,
            "name": name,
            "address": address,
            "phone": phone,
            "website": website,
            "lat": lat,
            "lng": lng,
            "rating": rating,
            "user_ratings_total": user_ratings_total,
            "types": types,
        })
    return enriched


def queries_from_file(path):
    qpath = Path(path)
    with open(qpath, "r", encoding="utf-8") as f:
        return [line.strip() for line in f if line.strip()]


def export_to_excel(rows, out_path):
    df = pd.DataFrame(rows)
    df.to_excel(out_path, index=False)


def main():
    parser = argparse.ArgumentParser(description="Google Places leads scraper")
    parser.add_argument("--query", help="Single text query, e.g. 'plumbers in Manchester'")
    parser.add_argument("--queries-file", help="File with one query per line")
    parser.add_argument("--output", required=True, help="Output Excel file path")
    parser.add_argument("--config", default="config.yaml", help="Path to config YAML (api_key)")
    parser.add_argument("--max-per-query", type=int, default=60, help="Max results per query")
    args = parser.parse_args()

    cfg = load_config(args.config)
    api_key = cfg.get("api_key")
    if not api_key or api_key == "YOUR_GOOGLE_API_KEY":
        raise SystemExit("Please set a valid Google API key in config.yaml")

    queries = []
    if args.query:
        queries.append(args.query)
    if args.queries_file:
        queries.extend(queries_from_file(args.queries_file))
    if not queries:
        raise SystemExit("No queries provided. Use --query or --queries-file")

    all_rows = []
    for q in queries:
        print(f"Searching: {q}")
        items = text_search(q, api_key, max_results=args.max_per_query)
        enriched = enrich_places(items, api_key)
        for r in enriched:
            r["source_query"] = q
        all_rows.extend(enriched)
        # brief pause to avoid hitting quota too fast
        time.sleep(1)

    if not all_rows:
        print("No results found.")
    else:
        out = Path(args.output)
        export_to_excel(all_rows, out)
        print(f"Exported {len(all_rows)} rows to {out}")


if __name__ == "__main__":
    main()
