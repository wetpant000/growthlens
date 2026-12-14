"""GrowthLens API. Start it from the backend folder with:

    .venv/bin/uvicorn app.main:app --reload --port 8000

Interactive documentation for every endpoint: http://localhost:8000/docs
"""
import json
import os
import re
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import indicators as ind
from . import insights, jobs, market, routes_auth, routes_user, universe
from .auth import create_token, current_user, hash_password, verify_password
from .db import Alert, LoginCode, Notification, User, WatchlistItem, get_db, init_db
from .health import health_score
from .news import FINBERT_ENABLED, MARKET_TOPICS, add_impact, company_news, load_sentiment_model, market_news
from .predict import MODEL_DIR, predict

DISCLAIMER = "GrowthLens is an educational and informational tool, not investment advice."

app = FastAPI(title="GrowthLens API", description=DISCLAIMER)
app.add_middleware(
    CORSMiddleware,
    # the website in development, and the Android app (Capacitor serves the app from these origins)
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174", "http://127.0.0.1:5174", "https://localhost", "capacitor://localhost",
                   "http://localhost"]
                  # deployed website addresses, comma-separated, e.g. CORS_ORIGINS=https://growthlens.vercel.app
                  + [o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()],
    # the website on Vercel (production and preview addresses), which the Android app also loads
    allow_origin_regex=r"https://growthlens[a-z0-9-]*\.vercel\.app",
    allow_methods=["*"], allow_headers=["*"],
)
init_db()
app.include_router(routes_auth.router)
app.include_router(routes_user.router)
routes_user.start_alert_checker()
insights.start_grader()
# Keep the home screen's market data warm so pages open fast.
jobs.run_every("market-refresh", "Refresh market data", lambda: (
    market.batch_quotes(tuple(universe.TRENDING_UNIVERSE)), market.indices_live(), market.commodities()), 300)
# Load FinBERT in the background at startup, so the first news request doesn't wait for it.
if FINBERT_ENABLED:
    threading.Thread(target=load_sentiment_model, daemon=True).start()

SYMBOL_RE = re.compile(r"^[A-Za-z0-9&\-_.]{1,20}$")


def ticker_for(symbol: str, exchange: str) -> str:
    if not SYMBOL_RE.match(symbol) or exchange not in ("NSE", "BSE"):
        raise HTTPException(400, "Invalid symbol or exchange")
    return market.yahoo_symbol(symbol, exchange)


def company_name(symbol: str, ticker: str) -> str:
    name = universe.name_for(symbol) or market.fundamentals(ticker)["name"] or symbol
    return re.sub(r"\s+(Limited|Ltd\.?)$", "", name, flags=re.I)


def not_found(fn, *args):
    try:
        return fn(*args)
    except LookupError as e:
        raise HTTPException(404, str(e))


# ---------- accounts ----------
class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)  # bcrypt only uses the first 72 bytes


@app.post("/api/auth/signup")
def signup(body: Credentials, db: Session = Depends(get_db)):
    user = User(email=body.email.lower(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    return {"token": create_token(user.id), "email": user.email}


@app.post("/api/auth/login")
def login(body: Credentials, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    # same message for "no account" and "wrong password", so attackers can't discover emails
    # accounts made with Google or an email code have no password ("!"), so password login can't match them
    if user is None or not user.password_hash.startswith("$2") or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"token": create_token(user.id), "email": user.email}


@app.get("/api/auth/me")
def me(user: User = Depends(current_user)):
    return {"email": user.email, "member_since": user.created_at.date().isoformat()}


@app.delete("/api/auth/me")
def delete_account(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Deletes the account and everything stored for it (required by Google Play for apps with sign-up)."""
    for model in (WatchlistItem, Alert, Notification):
        db.execute(delete(model).where(model.user_id == user.id))
    db.execute(delete(LoginCode).where(LoginCode.email == user.email))
    db.delete(user)
    db.commit()
    return {"deleted": True}


# ---------- market and stocks ----------
@app.get("/api/meta")
def meta():
    return {"disclaimer": DISCLAIMER, "status": market.market_status()}


@app.get("/api/evaluation")
def evaluation():
    """Test results behind the "How we test" page: the prediction model's held-out test and the Health Score backtest."""
    out = {}
    for key, name in (("prediction", "metrics.json"), ("health", "health_eval.json")):
        path = os.path.join(MODEL_DIR, name)
        if os.path.exists(path):
            with open(path) as fh:
                out[key] = json.load(fh)
    return out


@app.get("/api/market")
def market_mood():
    return market.market_overview()


def _rows(symbols):
    """Name + latest price/change for a list of symbols, skipping any Yahoo has no data for."""
    quotes = market.batch_quotes(tuple(symbols))
    return [{"symbol": s, "name": universe.name_for(s), **quotes[s]} for s in symbols if s in quotes]


POPULAR = ["RELIANCE", "HDFCBANK", "TCS", "INFY"]  # well-known large caps for the home grid


@app.get("/api/trending")
def trending(limit: int = Query(10, ge=1, le=25)):
    rows = _rows(universe.TRENDING_UNIVERSE)
    return {
        "status": market.market_status(), "scanned": len(rows),
        "movers": sorted(rows, key=lambda r: abs(r["change_pct"]), reverse=True)[:limit],  # biggest moves either way
        "gainers": sorted([r for r in rows if r["change_pct"] > 0], key=lambda r: -r["change_pct"])[:limit],
        "losers": sorted([r for r in rows if r["change_pct"] < 0], key=lambda r: r["change_pct"])[:limit],
        # today's volume vs its 20-day average: unusual interest
        "volume": sorted([r for r in rows if r.get("volume_ratio")], key=lambda r: -r["volume_ratio"])[:limit],
        "popular": [r for s in POPULAR for r in rows if r["symbol"] == s],
    }


@app.get("/api/sectors")
def sectors():
    return market.sector_snapshot()


@app.get("/api/sectors/{key}")
def sector(key: str):
    sec = universe.SECTORS.get(key)
    if sec is None:
        raise HTTPException(404, "Unknown sector")
    try:
        index = market.quote(sec["index"])
    except LookupError:
        index = None
    stocks = sorted(_rows(sec["stocks"]), key=lambda r: -r["change_pct"])
    return {"key": key, "name": sec["name"], "index_name": sec.get("index_name", f"Nifty {sec['name']}"), "index": index, "status": market.market_status(), "stocks": stocks,
            "up": sum(r["change_pct"] > 0 for r in stocks), "down": sum(r["change_pct"] < 0 for r in stocks)}


@app.get("/api/indices")
def indices():
    return {"status": market.market_status(), "indices": market.indices_live()}


def _index(key: str):
    if key not in market.ALL_INDICES:
        raise HTTPException(404, "Unknown index")
    return market.ALL_INDICES[key]


@app.get("/api/index/{key}")
def index_overview(key: str):
    ticker, name = _index(key)
    return {"key": key, "name": name, "ticker": ticker, "sector": market.SECTOR_OF_INDEX.get(key),
            "quote": not_found(market.quote, ticker), "status": market.market_status()}


@app.get("/api/index/{key}/stocks")
def index_stocks(key: str):
    """The index's member companies with live price and day change, biggest gainers first."""
    _index(key)
    if key == "vix":
        return {"stocks": [], "official": True,
                "note": "India VIX is calculated from Nifty option prices, so it has no member companies."}
    members, official = universe.index_members(key)
    if not members:
        return {"stocks": [], "official": official, "note": "The member list is unavailable right now."}
    quotes = market.batch_quotes(tuple(m["symbol"] for m in members))
    rows = [{**m, **quotes[m["symbol"]]} for m in members if m["symbol"] in quotes]
    rows.sort(key=lambda r: -r["change_pct"])
    return {"stocks": rows, "official": official, "count": len(members),
            "up": sum(r["change_pct"] > 0 for r in rows), "down": sum(r["change_pct"] < 0 for r in rows),
            "note": None if official else "Approximate list: BSE doesn’t publish a free download of Sensex members."}


@app.get("/api/index/{key}/chart")
def index_chart(key: str, range: str = "1D"):
    if range not in market.RANGES:
        raise HTTPException(400, f"range must be one of {list(market.RANGES)}")
    return not_found(market.chart, _index(key)[0], range)


@app.get("/api/search")
def search(q: str = Query(min_length=1, max_length=40)):
    return universe.search(q)


@app.get("/api/stocks/{symbol}")
def overview(symbol: str, exchange: str = "NSE"):
    t = ticker_for(symbol, exchange)
    q = not_found(market.quote, t)
    f = market.fundamentals(t)
    return {"symbol": symbol.upper(), "exchange": exchange, "ticker": t, "name": company_name(symbol, t),
            "quote": q, "fundamentals": f, "status": market.market_status()}


@app.get("/api/stocks/{symbol}/chart")
def chart(symbol: str, exchange: str = "NSE", range: str = "6M"):
    if range not in market.RANGES:
        raise HTTPException(400, f"range must be one of {list(market.RANGES)}")
    return not_found(market.chart, ticker_for(symbol, exchange), range)


@app.get("/api/stocks/{symbol}/technicals")
def technicals(symbol: str, exchange: str = "NSE"):
    c = not_found(market.daily_history, ticker_for(symbol, exchange), "2y")["Close"]
    r = float(ind.rsi(c).iloc[-1])
    line, signal, _ = ind.macd(c)
    s20, s50, s200 = (float(ind.sma(c, n).iloc[-1]) for n in (20, 50, 200))
    vol = float(ind.volatility(c, 30).iloc[-1])
    p = float(c.iloc[-1])
    items = [
        {"name": "RSI (14)", "value": round(r, 1),
         "meaning": "Overbought (above 70)" if r > 70 else "Oversold (below 30)" if r < 30 else "Neutral zone (30-70)"},
        {"name": "MACD", "value": round(float(line.iloc[-1] - signal.iloc[-1]), 2),
         "meaning": "Above its signal line: momentum improving" if line.iloc[-1] > signal.iloc[-1]
         else "Below its signal line: momentum weakening"},
        {"name": "20-day average", "value": round(s20, 2), "meaning": f"Price is {(p / s20 - 1) * 100:+.1f}% from it"},
        {"name": "50-day average", "value": round(s50, 2), "meaning": f"Price is {(p / s50 - 1) * 100:+.1f}% from it"},
        {"name": "200-day average", "value": round(s200, 2),
         "meaning": f"Price is {(p / s200 - 1) * 100:+.1f}% from it ({'long-term uptrend' if p > s200 else 'long-term downtrend'})"},
        {"name": "Volatility (30-day)", "value": f"{vol * 100:.0f}% a year",
         "meaning": "Typical yearly swing; Nifty is usually around 10-20%."},
    ]
    return {"as_of": c.index[-1].strftime("%Y-%m-%d"), "items": items}


@app.get("/api/stocks/{symbol}/news")
def news(symbol: str, exchange: str = "NSE"):
    t = ticker_for(symbol, exchange)
    base = company_news(company_name(symbol, t))
    try:
        stock = market.daily_history(t, "2y")
        nifty = market.daily_history("^NSEI", "2y")["Close"]
    except LookupError:
        return {**base, "summary": None}
    return add_impact(base, stock, nifty)


@app.get("/api/stocks/{symbol}/health")
def health(symbol: str, exchange: str = "NSE"):
    t = ticker_for(symbol, exchange)
    stock = not_found(market.daily_history, t, "2y")
    nifty = market.daily_history("^NSEI", "2y")["Close"]
    news_avg = company_news(company_name(symbol, t))["average_sentiment"]
    return health_score(stock, nifty, market.fundamentals(t), news_avg)


@app.get("/api/stocks/{symbol}/prediction")
def prediction(symbol: str, exchange: str = "NSE"):
    t = ticker_for(symbol, exchange)
    stock = not_found(market.daily_history, t, "2y")
    nifty = market.daily_history("^NSEI", "2y")["Close"]
    vix = market.daily_history("^INDIAVIX", "2y")["Close"]
    result = predict(stock, nifty, vix)
    insights.log_prediction(symbol, exchange, result)  # every forecast shown goes into the public track record
    return result


@app.get("/api/stocks/{symbol}/why")
def why(symbol: str, exchange: str = "NSE"):
    return not_found(insights.why_moved, symbol.upper(), exchange, ticker_for(symbol, exchange))


@app.get("/api/stocks/{symbol}/risk")
def risk(symbol: str, exchange: str = "NSE"):
    return not_found(insights.risk_check, symbol.upper(), ticker_for(symbol, exchange))


@app.get("/api/macro")
def macro():
    return insights.macro_ripple()


@app.get("/api/track-record")
def track_record():
    insights.grade_predictions()
    return insights.track_record()


@app.get("/api/commodities")
def commodities():
    return market.commodities()


@app.get("/api/news/market")
def news_market(topic: str = "market"):
    if topic not in MARKET_TOPICS:
        raise HTTPException(400, f"topic must be one of {list(MARKET_TOPICS)}")
    return market_news(topic)


@app.get("/api/automation")
def automation():
    return {"jobs": jobs.status(), "tracked_stocks": len(universe.TRENDING_UNIVERSE), "status": market.market_status()}


_last_manual_run = {"at": None}


@app.post("/api/automation/run")
def automation_run():
    """'Update now': runs every job once, at most once a minute so the button can't overload the server."""
    now = datetime.now(market.IST)
    if _last_manual_run["at"] and (now - _last_manual_run["at"]).total_seconds() < 60:
        raise HTTPException(429, "Updated less than a minute ago. Try again shortly.")
    _last_manual_run["at"] = now
    for name in jobs.JOBS:
        threading.Thread(target=jobs.run_now, args=(name,), daemon=True).start()
    return {"started": list(jobs.JOBS)}


def _compare_one(symbol: str):
    t = ticker_for(symbol, "NSE")
    stock = market.daily_history(t, "2y")
    nifty = market.daily_history("^NSEI", "2y")["Close"]
    vix = market.daily_history("^INDIAVIX", "2y")["Close"]
    c = stock["Close"]
    q, f = market.quote(t), market.fundamentals(t)
    year = c[c.index >= c.index[-1] - pd.Timedelta(days=365)]
    weekly = year.resample("W-FRI").last().dropna()
    h = health_score(stock, nifty, f, company_news(company_name(symbol, t))["average_sentiment"])
    p = predict(stock, nifty, vix)
    if p.get("available"):
        insights.log_prediction(symbol, "NSE", p)
    return {
        "symbol": symbol, "name": company_name(symbol, t), "sector": f.get("sector"),
        "price": q["price"], "change_pct": q["change_pct"], "market_cap": q.get("market_cap"),
        "return_1y_pct": round((float(year.iloc[-1]) / float(year.iloc[0]) - 1) * 100, 2),
        "volatility_pct": round(float(ind.volatility(c, 30).iloc[-1]) * 100, 1),
        "pe": f.get("pe"), "pb": f.get("pb"), "roe": f.get("roe"), "debt_to_equity": f.get("debt_to_equity"),
        "dividend_yield": f.get("dividend_yield"), "profit_margin": f.get("profit_margin"),
        "health": {"score": h["score"], "band": h["band"]},
        "prediction": {"direction": p["direction"], "prob_up": p["prob_up"]} if p.get("available") else None,
        # 1-year price rebased to 100, so stocks at very different prices share one chart
        "series": [{"time": d.strftime("%Y-%m-%d"), "value": round(float(v) / float(weekly.iloc[0]) * 100, 2)}
                   for d, v in weekly.items()],
    }


@app.get("/api/compare")
def compare(symbols: str = Query(min_length=1, max_length=100)):
    syms = list(dict.fromkeys(s.strip().upper() for s in symbols.split(",") if s.strip()))
    if not 2 <= len(syms) <= 4:
        raise HTTPException(400, "Pick 2 to 4 stocks to compare.")
    with ThreadPoolExecutor(4) as pool:
        results = list(pool.map(lambda s: _safe(_compare_one, s), syms))
    return {"stocks": [r for r in results if r], "missing": [s for s, r in zip(syms, results) if not r]}


def _safe(fn, *args):
    try:
        return fn(*args)
    except (LookupError, HTTPException):
        return None


# ---------- watchlist (login required) ----------
class WatchItem(BaseModel):
    symbol: str
    exchange: str = "NSE"


@app.get("/api/watchlist")
def get_watchlist(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(WatchlistItem).where(WatchlistItem.user_id == user.id)
                      .order_by(WatchlistItem.added_at)).all()
    out = []
    for r in rows:
        item = {"symbol": r.symbol, "exchange": r.exchange, "name": universe.name_for(r.symbol)}
        try:
            q = market.quote(market.yahoo_symbol(r.symbol, r.exchange))
            item.update(price=q["price"], change_pct=q["change_pct"])
        except Exception:
            item.update(price=None, change_pct=None)
        out.append(item)
    return out


@app.post("/api/watchlist", status_code=201)
def add_watch(body: WatchItem, user: User = Depends(current_user), db: Session = Depends(get_db)):
    ticker_for(body.symbol, body.exchange)  # validates input
    db.add(WatchlistItem(user_id=user.id, symbol=body.symbol.upper(), exchange=body.exchange))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()  # already in the watchlist: nothing to do
    return {"ok": True}


@app.delete("/api/watchlist/{exchange}/{symbol}")
def remove_watch(exchange: str, symbol: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(WatchlistItem).where(WatchlistItem.user_id == user.id,
                                                WatchlistItem.symbol == symbol.upper(),
                                                WatchlistItem.exchange == exchange))
    if row:
        db.delete(row)
        db.commit()
    return {"ok": True}
