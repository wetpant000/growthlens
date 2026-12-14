"""Market data from Yahoo Finance (free).

NSE stocks use the ".NS" suffix, BSE stocks ".BO". Prices during market hours can lag
the exchange by up to about 15 minutes; truly real-time exchange feeds are paid.
Every call is cached so we don't hit Yahoo on each page load.
"""
import json
import os
import threading
import time
from datetime import datetime, time as dtime
from functools import lru_cache, wraps
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import yfinance as yf

from .universe import SECTORS

IST = ZoneInfo("Asia/Kolkata")

INDICES = [
    ("^NSEI", "Nifty 50"), ("^BSESN", "Sensex"), ("^NSEBANK", "Nifty Bank"), ("^INDIAVIX", "India VIX"),
]


# ---------- tiny in-memory cache ----------
_cache: dict = {}
_lock = threading.Lock()


STALE_SECONDS = 3600  # an expired value up to this old is served at once while a fresh one loads
_refreshing = set()


def cached(ttl_seconds):
    """Cache results for ttl_seconds. After that, the old value is still returned straight away and a background
    thread fetches a fresh one, so users don't wait for slow downloads (stale-while-revalidate)."""
    def deco(fn):
        def refresh(key, args):
            try:
                value = fn(*args)
                with _lock:
                    _cache[key] = (time.time() + ttl_seconds, value)
            except Exception:
                pass  # keep serving the old value; the next request tries again
            finally:
                with _lock:
                    _refreshing.discard(key)

        @wraps(fn)
        def wrapper(*args):
            key = (fn.__name__, args)
            now = time.time()
            with _lock:
                hit = _cache.get(key)
                if hit and hit[0] > now:
                    return hit[1]
                if hit and now - hit[0] < STALE_SECONDS:
                    if key not in _refreshing:
                        _refreshing.add(key)
                        threading.Thread(target=refresh, args=(key, args), daemon=True).start()
                    return hit[1]
            value = fn(*args)
            with _lock:
                _cache[key] = (time.time() + ttl_seconds, value)
            return value
        return wrapper
    return deco


def yahoo_symbol(symbol: str, exchange: str) -> str:
    return f"{symbol.upper()}.{'BO' if exchange == 'BSE' else 'NS'}"


def market_status():
    """NSE normal session is 9:15-15:30 IST, Monday-Friday (exchange holidays not handled)."""
    now = datetime.now(IST)
    is_open = now.weekday() < 5 and dtime(9, 15) <= now.time() <= dtime(15, 30)
    return {"open": is_open, "as_of": now.isoformat(timespec="seconds"),
            "note": "Free Yahoo Finance data."}


def _num(x):
    try:
        x = float(x)
        return None if pd.isna(x) else round(x, 2)
    except (TypeError, ValueError):
        return None


@cached(15)  # refreshed often so prices stay as close to live as free data allows
def quote(ticker: str):
    try:
        fi = yf.Ticker(ticker).fast_info
        last, prev = _num(fi.get("lastPrice")), _num(fi.get("previousClose"))
    except Exception:  # yfinance raises assorted errors for unknown symbols
        last, prev = None, None
    if last is None:
        raise LookupError(f"No price data for {ticker}")
    change = round(last - prev, 2) if prev else None
    return {
        "price": last, "previous_close": prev, "change": change,
        "change_pct": round(change / prev * 100, 2) if prev else None,
        "open": _num(fi.get("open")), "day_high": _num(fi.get("dayHigh")), "day_low": _num(fi.get("dayLow")),
        "year_high": _num(fi.get("yearHigh")), "year_low": _num(fi.get("yearLow")),
        "market_cap": _num(fi.get("marketCap")), "volume": _num(fi.get("lastVolume")),
    }


def fundamentals(ticker: str):
    """Company details and ratios. Yahoo's .info is slow, so good answers are cached for 6 hours;
    failures are not cached, so the next request tries again."""
    try:
        return _fundamentals(ticker)
    except LookupError:
        saved = _snapshot_companies().get(ticker.rsplit(".", 1)[0])
        return {**saved, "snapshot": True} if saved else _fundamentals_from({})


_SNAPSHOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "snapshot", "fundamentals.json")


@lru_cache(maxsize=1)
def _snapshot_companies():
    """Saved company data (build_fundamentals.py), used when Yahoo refuses this server's requests."""
    try:
        with open(_SNAPSHOT) as fh:
            return json.load(fh)["companies"]
    except (OSError, ValueError, KeyError):
        return {}


@cached(6 * 3600)
def _fundamentals(ticker: str):
    info = {}
    for attempt in range(2):
        try:
            info = yf.Ticker(ticker).info or {}
        except Exception as e:
            print(f"[fundamentals] {ticker}: {type(e).__name__}: {str(e)[:150]}", flush=True)
        if info.get("longName") or info.get("shortName") or info.get("trailingPE") is not None:
            return _fundamentals_from(info)
        time.sleep(1 + attempt)
    raise LookupError(f"No company data from Yahoo for {ticker}")  # raising skips the cache


def _fundamentals_from(info: dict):
    return {
        "name": info.get("longName") or info.get("shortName"),
        "sector": info.get("sector"), "industry": info.get("industry"),
        "pe": _num(info.get("trailingPE")), "pb": _num(info.get("priceToBook")),
        "roe": _num(info.get("returnOnEquity")),
        # Yahoo reports debt-to-equity as a percentage (e.g. 35.2 means 0.352)
        "debt_to_equity": _num(info["debtToEquity"] / 100) if info.get("debtToEquity") is not None else None,
        "earnings_growth": _num(info.get("earningsGrowth")), "profit_margin": _num(info.get("profitMargins")),
        "dividend_yield": _num(info.get("dividendYield")),
        # "About company"
        "summary": info.get("longBusinessSummary"), "website": info.get("website"),
        "employees": info.get("fullTimeEmployees"),
        "headquarters": ", ".join(x for x in (info.get("city"), info.get("state"), info.get("country")) if x) or None,
    }


@cached(15 * 60)
def daily_history(ticker: str, period: str = "2y") -> pd.DataFrame:
    """Daily OHLCV, adjusted for splits and bonuses (not dividends)."""
    df = yf.Ticker(ticker).history(period=period, interval="1d", auto_adjust=False)
    if df.empty:
        raise LookupError(f"No history for {ticker}")
    df.index = df.index.tz_localize(None).normalize()
    return df[["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])


RANGES = {"1D": ("1d", "1m"), "1W": ("5d", "15m"), "1M": ("1mo", "1d"), "3M": ("3mo", "1d"), "6M": ("6mo", "1d"),
          "1Y": ("1y", "1d"), "5Y": ("5y", "1wk")}


@cached(20)
def chart(ticker: str, rng: str):
    period, interval = RANGES[rng]
    df = yf.Ticker(ticker).history(period=period, interval=interval, auto_adjust=False)
    if df.empty:
        raise LookupError(f"No chart data for {ticker}")
    intraday = interval.endswith("m")
    # Moving averages need earlier data than the visible range, so compute them on 2 years of daily closes.
    ma = None
    if not intraday:
        full = daily_history(ticker, "2y")["Close"] if interval == "1d" else df["Close"]
        ma = pd.DataFrame({"sma20": full.rolling(20).mean(), "sma50": full.rolling(50).mean()})
    points = []
    for ts, row in df.iterrows():
        if pd.isna(row["Close"]):
            continue
        if intraday:
            # lightweight-charts shows times as UTC, so shift by +5:30 to display IST clock times
            t = int(ts.timestamp()) + 19800
        else:
            t = ts.strftime("%Y-%m-%d")
        p = {"time": t, "open": _num(row["Open"]), "high": _num(row["High"]), "low": _num(row["Low"]),
             "close": _num(row["Close"]), "volume": int(row["Volume"] or 0)}
        if ma is not None:
            key = ts.tz_localize(None).normalize() if interval == "1d" else ts
            if key in ma.index:
                p["sma20"], p["sma50"] = _num(ma.at[key, "sma20"]), _num(ma.at[key, "sma50"])
        points.append(p)
    # On the 5Y view each point is one week, so the averages are 20- and 50-WEEK averages.
    ma_unit = None if intraday else ("week" if interval == "1wk" else "day")
    return {"range": rng, "intraday": intraday, "ma_unit": ma_unit, "points": points}


def _snapshot(pairs):
    out = []
    for sym, name in pairs:
        try:
            q = quote(sym)
            out.append({"symbol": sym, "name": name, "price": q["price"], "change_pct": q["change_pct"]})
        except Exception:
            out.append({"symbol": sym, "name": name, "price": None, "change_pct": None})
    return out


@cached(30 * 60)
def fii_dii():
    """Daily FII/DII cash-market flows from NSE. NSE needs a browser-like session first;
    if it blocks us we return None and the app shows 'unavailable'."""
    try:
        s = requests.Session()
        s.headers.update({"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124 Safari/537.36",
                          "Accept": "application/json", "Referer": "https://www.nseindia.com/"})
        s.get("https://www.nseindia.com/", timeout=10)
        rows = s.get("https://www.nseindia.com/api/fiidiiTradeReact", timeout=10).json()
        out = {}
        for r in rows:
            kind = "fii" if "FII" in r.get("category", "").upper() else "dii"
            out[kind] = {"date": r.get("date"), **{k: _num(str(r.get(f"{k}Value", "")).replace(",", ""))
                                                   for k in ("buy", "sell", "net")}}
        return out or None
    except Exception:
        return None


def sector_snapshot():
    snaps = _snapshot([(s["index"], s["name"]) for s in SECTORS.values()])
    return [{"key": key, **snap} for key, snap in zip(SECTORS, snaps)]


@cached(60)
def market_overview():
    return {"status": market_status(), "indices": _snapshot(INDICES), "sectors": sector_snapshot(),
            "fii_dii": fii_dii()}


@cached(120)
def batch_quotes(symbols: tuple) -> dict:
    """Latest price and day change for many NSE stocks in ONE Yahoo request (much faster than one by one).
    Also returns today's volume compared with the 20-day average, a sign of unusual interest."""
    tickers = [f"{s}.NS" for s in symbols]
    raw = yf.download(tickers, period="2mo", interval="1d", auto_adjust=False, group_by="ticker",
                      progress=False, threads=True)
    out = {}
    for sym, t in zip(symbols, tickers):
        try:
            df = raw[t][["Close", "Volume"]].dropna(subset=["Close"])
        except KeyError:
            continue  # Yahoo had no data for this symbol (renamed or delisted)
        if len(df) < 2:
            continue
        last, prev = float(df["Close"].iloc[-1]), float(df["Close"].iloc[-2])
        avg_vol = df["Volume"].iloc[-21:-1].mean()
        out[sym] = {"price": round(last, 2), "change_pct": round((last / prev - 1) * 100, 2),
                    "volume_ratio": round(float(df["Volume"].iloc[-1] / avg_vol), 2) if avg_vol else None}
    return out


# ---------- every market index, with an intraday sparkline ----------
# key -> (Yahoo ticker, display name). Sector indices come from universe.SECTORS (banks = Nifty Bank, already listed).
ALL_INDICES = {"nifty50": ("^NSEI", "Nifty 50"), "sensex": ("^BSESN", "Sensex"),
               "banknifty": ("^NSEBANK", "Nifty Bank"), "vix": ("^INDIAVIX", "India VIX")}
ALL_INDICES.update({k: (v["index"], v.get("index_name", f"Nifty {v['name']}"))
                    for k, v in SECTORS.items() if v["index"] != "^NSEBANK"})
SECTOR_OF_INDEX = {k: k for k in SECTORS}  # index key -> sector page key
SECTOR_OF_INDEX["banknifty"] = "banks"


@cached(15)
def indices_live():
    """All indices in ONE Yahoo request: 1-minute bars for the last few sessions. The latest session gives the
    sparkline and live value; the session before it gives the previous close for the day's change."""
    tickers = [t for t, _ in ALL_INDICES.values()]
    raw = yf.download(tickers, period="5d", interval="1m", auto_adjust=False, group_by="ticker",
                      progress=False, threads=True)
    out = []
    for key, (t, name) in ALL_INDICES.items():
        item = {"key": key, "name": name, "price": None, "change_pct": None, "spark": [], "sector": SECTOR_OF_INDEX.get(key)}
        try:
            close = raw[t]["Close"].dropna()
            close.index = close.index.tz_convert(IST)
            days = sorted(set(close.index.date))
            today = close[close.index.date == days[-1]]
            prev = close[close.index.date == days[-2]].iloc[-1] if len(days) > 1 else None
            last = float(today.iloc[-1])
            step = max(1, len(today) // 90)  # about 90 points is plenty for a tiny chart
            item.update(price=round(last, 2), prev_close=round(float(prev), 2) if prev is not None else None,
                        change_pct=round((last / float(prev) - 1) * 100, 2) if prev is not None else None,
                        spark=[round(float(v), 2) for v in today.iloc[::step]] + [round(last, 2)],
                        as_of=today.index[-1].isoformat(timespec="minutes"))
        except Exception:
            pass
        out.append(item)
    return out


# ---------- commodities and the rupee ----------
COMMODITIES = [("gold", "GC=F", "Gold", "USD / troy oz"), ("silver", "SI=F", "Silver", "USD / troy oz"),
               ("crude", "BZ=F", "Brent crude", "USD / barrel"), ("usdinr", "INR=X", "USD / INR", "₹ per US dollar")]
TROY_OZ_G = 31.1035


@cached(60)
def commodities():
    out = {}
    for key, t, name, unit in COMMODITIES:
        try:
            q = quote(t)
            out[key] = {"key": key, "name": name, "unit": unit, "price": q["price"], "change_pct": q["change_pct"]}
        except Exception:
            out[key] = {"key": key, "name": name, "unit": unit, "price": None, "change_pct": None}
    # Rough rupee price per 10 g (international price × exchange rate; Indian prices add import duty and GST).
    usd = out["usdinr"]["price"]
    for key in ("gold", "silver"):
        p = out[key]["price"]
        out[key]["inr_10g"] = round(p * usd / TROY_OZ_G * 10) if p and usd else None
    return {"status": market_status(), "items": list(out.values())}
