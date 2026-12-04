"""The list of companies users can search.

NSE publishes its full equity list as a free CSV. We download it once a day and keep a
copy on disk, so search still works if NSE is unreachable. BSE lists most of the same
companies, so the same symbols are used with Yahoo's ".BO" suffix for BSE prices.
"""
import io
import os
import time

import pandas as pd
import requests

from .db import BASE_DIR

NSE_LIST_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"
CACHE_FILE = os.path.join(BASE_DIR, "data", "nse_equity_list.csv")
MAX_AGE = 24 * 3600

# Large, liquid stocks used to train the prediction model (close to the Nifty 50, not an exact copy).
TRAIN_UNIVERSE = [
    "RELIANCE", "HDFCBANK", "ICICIBANK", "INFY", "TCS", "BHARTIARTL", "ITC", "LT", "SBIN", "AXISBANK",
    "KOTAKBANK", "HINDUNILVR", "BAJFINANCE", "M&M", "MARUTI", "SUNPHARMA", "HCLTECH", "NTPC", "TITAN",
    "ULTRACEMCO", "POWERGRID", "ONGC", "ADANIENT", "ADANIPORTS", "ASIANPAINT", "BAJAJFINSV", "BAJAJ-AUTO",
    "COALINDIA", "NESTLEIND", "JSWSTEEL", "TATASTEEL", "WIPRO", "TECHM", "GRASIM", "HINDALCO", "CIPLA",
    "DRREDDY", "EICHERMOT", "HEROMOTOCO", "APOLLOHOSP", "TATACONSUM", "SBILIFE", "HDFCLIFE", "BRITANNIA",
    "INDUSINDBK", "BEL", "TRENT", "SHRIRAMFIN",
]

# Sector pages: the NSE sector index plus major stocks in that sector (a hand-picked list, not the full index).
SECTORS = {
    "it": {"name": "IT", "index": "^CNXIT",
           "stocks": ["TCS", "INFY", "HCLTECH", "WIPRO", "TECHM", "PERSISTENT", "COFORGE", "MPHASIS"]},
    "banks": {"name": "Banks", "index": "^NSEBANK", "index_name": "Nifty Bank",
              "stocks": ["HDFCBANK", "ICICIBANK", "SBIN", "KOTAKBANK", "AXISBANK", "INDUSINDBK", "BANKBARODA",
                         "PNB", "FEDERALBNK", "AUBANK"]},
    "auto": {"name": "Auto", "index": "^CNXAUTO",
             "stocks": ["M&M", "MARUTI", "BAJAJ-AUTO", "EICHERMOT", "HEROMOTOCO", "TVSMOTOR", "ASHOKLEY",
                        "BOSCHLTD", "MOTHERSON"]},
    "pharma": {"name": "Pharma", "index": "^CNXPHARMA",
               "stocks": ["SUNPHARMA", "CIPLA", "DRREDDY", "DIVISLAB", "LUPIN", "AUROPHARMA", "ZYDUSLIFE",
                          "TORNTPHARM", "ALKEM"]},
    "fmcg": {"name": "FMCG", "index": "^CNXFMCG",
             "stocks": ["HINDUNILVR", "ITC", "NESTLEIND", "BRITANNIA", "TATACONSUM", "DABUR", "GODREJCP",
                        "MARICO", "COLPAL", "VBL"]},
    "metal": {"name": "Metal", "index": "^CNXMETAL",
              "stocks": ["TATASTEEL", "JSWSTEEL", "HINDALCO", "VEDL", "COALINDIA", "SAIL", "NMDC", "JINDALSTEL",
                         "NATIONALUM", "HINDZINC"]},
    "realty": {"name": "Realty", "index": "^CNXREALTY",
               "stocks": ["DLF", "GODREJPROP", "OBEROIRLTY", "PRESTIGE", "LODHA", "PHOENIXLTD", "BRIGADE"]},
    "energy": {"name": "Energy", "index": "^CNXENERGY",
               "stocks": ["RELIANCE", "ONGC", "NTPC", "POWERGRID", "BPCL", "IOC", "TATAPOWER", "ADANIGREEN", "GAIL"]},
}

# Stocks scanned for "trending": the training list plus every sector stock (~90 large companies).
TRENDING_UNIVERSE = sorted(set(TRAIN_UNIVERSE) | {s for sec in SECTORS.values() for s in sec["stocks"]})

_companies: pd.DataFrame | None = None
_loaded_at = 0.0


def _download():
    r = requests.get(NSE_LIST_URL, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
    r.raise_for_status()
    df = pd.read_csv(io.StringIO(r.text))
    df.columns = [c.strip() for c in df.columns]
    df = df[df["SERIES"].str.strip().isin(["EQ", "BE", "BZ", "SM", "ST"])]
    df = df.rename(columns={"SYMBOL": "symbol", "NAME OF COMPANY": "name"})[["symbol", "name"]]
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    df.to_csv(CACHE_FILE, index=False)
    return df


def companies() -> pd.DataFrame:
    global _companies, _loaded_at
    if _companies is not None and time.time() - _loaded_at < MAX_AGE:
        return _companies
    fresh = os.path.exists(CACHE_FILE) and time.time() - os.path.getmtime(CACHE_FILE) < MAX_AGE
    try:
        df = pd.read_csv(CACHE_FILE) if fresh else _download()
    except Exception:
        if os.path.exists(CACHE_FILE):  # NSE unreachable: use yesterday's copy
            df = pd.read_csv(CACHE_FILE)
        else:
            df = pd.DataFrame({"symbol": TRAIN_UNIVERSE, "name": TRAIN_UNIVERSE})
    _companies, _loaded_at = df.fillna(""), time.time()
    return _companies


def search(q: str, limit: int = 15):
    q = q.strip().upper()
    if not q:
        return []
    df = companies()
    sym, name = df["symbol"].str.upper(), df["name"].str.upper()
    exact = df[sym == q]
    starts = df[sym.str.startswith(q) & (sym != q)]
    contains = df[name.str.contains(q, regex=False) & ~sym.str.startswith(q)]
    hits = pd.concat([exact, starts, contains]).head(limit)
    return hits.to_dict("records")


def name_for(symbol: str) -> str | None:
    df = companies()
    row = df[df["symbol"].str.upper() == symbol.upper()]
    return row["name"].iloc[0] if len(row) else None


# ---------- index member companies ----------
# NSE publishes each index's constituents as a free CSV; downloaded once a day and kept on disk.
NSE_INDEX_FILES = {"nifty50": "ind_nifty50list", "banknifty": "ind_niftybanklist", "it": "ind_niftyitlist",
                   "auto": "ind_niftyautolist", "pharma": "ind_niftypharmalist", "fmcg": "ind_niftyfmcglist",
                   "metal": "ind_niftymetallist", "realty": "ind_niftyrealtylist", "energy": "ind_niftyenergylist"}
# BSE has no free download of Sensex members, so this hand-made list is marked approximate in the app.
SENSEX_APPROX = ["ADANIPORTS", "ASIANPAINT", "AXISBANK", "BAJAJFINSV", "BAJFINANCE", "BEL", "BHARTIARTL", "ETERNAL",
                 "HCLTECH", "HDFCBANK", "HINDUNILVR", "ICICIBANK", "INFY", "ITC", "KOTAKBANK", "LT", "M&M", "MARUTI",
                 "NTPC", "POWERGRID", "RELIANCE", "SBIN", "SUNPHARMA", "TATASTEEL", "TCS", "TECHM", "TITAN", "TRENT",
                 "ULTRACEMCO"]


def index_members(key: str):
    """[{symbol, name, industry}] for an index key, plus whether the list is official or approximate."""
    if key == "sensex":
        return [{"symbol": s, "name": name_for(s), "industry": None} for s in SENSEX_APPROX], False
    if key not in NSE_INDEX_FILES:
        return [], True
    path = os.path.join(BASE_DIR, "data", f"index_{key}.csv")
    fresh = os.path.exists(path) and time.time() - os.path.getmtime(path) < MAX_AGE
    try:
        if fresh:
            df = pd.read_csv(path)
        else:
            url = f"https://archives.nseindia.com/content/indices/{NSE_INDEX_FILES[key]}.csv"
            r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            df = pd.read_csv(io.StringIO(r.text))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            df.to_csv(path, index=False)
    except Exception:
        if not os.path.exists(path):
            return [], True
        df = pd.read_csv(path)  # NSE unreachable: use the last saved list
    df.columns = [c.strip() for c in df.columns]
    return [{"symbol": r["Symbol"], "name": r["Company Name"], "industry": r.get("Industry")}
            for _, r in df.iterrows()], True
