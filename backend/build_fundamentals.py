"""Save company fundamentals for the Nifty 500 to snapshot/fundamentals.json.

Yahoo refuses company-profile requests from some cloud servers (Render's included), so the
deployed API falls back to this file. Fundamentals change about once a quarter; re-run this
on your own computer every month or so and commit the file:

    .venv/bin/python build_fundamentals.py
"""
import io
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pandas as pd
import requests

from app import market, universe

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "snapshot", "fundamentals.json")


def symbols():
    r = requests.get("https://archives.nseindia.com/content/indices/ind_nifty500list.csv", timeout=30,
                     headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    syms = set(pd.read_csv(io.StringIO(r.text))["Symbol"].str.strip())
    return sorted(syms | set(universe.TRENDING_UNIVERSE) | set(universe.TRAIN_UNIVERSE))


def fetch(sym):
    try:
        return sym, market._fundamentals(f"{sym}.NS")
    except LookupError:
        return sym, None


if __name__ == "__main__":
    syms = symbols()
    print(f"fetching {len(syms)} companies…", flush=True)
    with ThreadPoolExecutor(6) as pool:
        got = {s: f for s, f in pool.map(fetch, syms) if f}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as fh:
        json.dump({"as_of": date.today().isoformat(), "companies": got}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"saved {len(got)} of {len(syms)} to {OUT} ({os.path.getsize(OUT) // 1024} KB)")
