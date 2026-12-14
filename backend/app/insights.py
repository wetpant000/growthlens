"""GrowthLens's distinctive features:

1. Prediction track record: every forecast the app shows is logged when it is made and graded 5 trading days later.
2. "Why did it move today?": today's move split into market, sector and company-specific parts, matched with news.
3. Unusual activity check: public-data red flags often seen in pump-and-dump patterns (a warning, never an accusation).
4. Macro ripple: today's crude-oil and rupee moves, the sectors they usually affect, and how those sectors actually moved.
"""
import re
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from . import jobs, market, universe
from .db import PredictionLog, SessionLocal
from .news import company_news
from .predict import HORIZON

# ==================== 1. prediction track record ====================

def log_prediction(symbol: str, exchange: str, p: dict):
    """Save a forecast the first time it is shown for this stock and data date."""
    if not p.get("available"):
        return
    db = SessionLocal()
    try:
        db.add(PredictionLog(symbol=symbol.upper(), exchange=exchange, as_of=p["as_of"], direction=p["direction"],
                             prob_up=p["prob_up"], low=p["range"]["low"], high=p["range"]["high"],
                             last_close=p["last_close"], model_trained_on=p["model_metrics"].get("trained_on")))
        db.commit()
    except IntegrityError:
        db.rollback()  # already logged for this stock and date
    finally:
        db.close()


def grade_predictions():
    """Fill in the outcome of every forecast whose 5 trading days have passed."""
    db = SessionLocal()
    try:
        for row in db.scalars(select(PredictionLog).where(PredictionLog.hit.is_(None))):
            try:
                close = market.daily_history(market.yahoo_symbol(row.symbol, row.exchange), "2y")["Close"]
            except LookupError:
                continue
            pos = int(close.index.searchsorted(pd.Timestamp(row.as_of)))
            if pos >= len(close) or close.index[pos] != pd.Timestamp(row.as_of) or pos + HORIZON >= len(close):
                continue  # not 5 sessions yet (the last bar may still be today's, unfinished)
            out = float(close.iloc[pos + HORIZON])
            base = float(close.iloc[pos])
            row.outcome_date = close.index[pos + HORIZON].strftime("%Y-%m-%d")
            row.outcome_close = round(out, 2)
            row.went_up = out > base
            row.hit = row.went_up == (row.direction == "up")
            row.in_range = row.low <= out <= row.high
        db.commit()
    finally:
        db.close()


def start_grader(every_seconds: int = 3600):
    jobs.run_every("prediction-grader", "Grade past predictions", grade_predictions, every_seconds)


def track_record():
    db = SessionLocal()
    try:
        rows = db.scalars(select(PredictionLog).order_by(PredictionLog.as_of.desc(), PredictionLog.symbol)).all()
        graded = [r for r in rows if r.hit is not None]
        n = len(graded)

        def share(xs):
            return round(sum(xs) / len(xs) * 100, 1) if xs else None
        return {
            "logged": len(rows), "graded": n, "pending": len(rows) - n,
            "accuracy_pct": share([r.hit for r in graded]),
            "baseline_up_pct": share([r.went_up for r in graded]),  # what "always predict up" would have scored
            "range_hit_pct": share([r.in_range for r in graded]),
            "first_logged": min((r.as_of for r in rows), default=None),
            "recent": [{"symbol": r.symbol, "exchange": r.exchange, "as_of": r.as_of, "direction": r.direction,
                        "prob_up": r.prob_up, "low": r.low, "high": r.high, "last_close": r.last_close,
                        "outcome_date": r.outcome_date, "outcome_close": r.outcome_close, "hit": r.hit,
                        "in_range": r.in_range} for r in rows[:40]],
        }
    finally:
        db.close()


# ==================== 2. why did it move today? ====================

# Yahoo's sector names mapped to the closest NSE sector index we track (rough for some industries).
YAHOO_SECTOR_TO_KEY = {"Technology": "it", "Financial Services": "banks", "Healthcare": "pharma",
                       "Consumer Defensive": "fmcg", "Basic Materials": "metal", "Real Estate": "realty",
                       "Energy": "energy", "Utilities": "energy", "Consumer Cyclical": "auto"}


def sector_for(symbol: str, yahoo_sector: str | None):
    """(sector key, exact?) — from our sector lists first, then Yahoo's sector name."""
    for key, sec in universe.SECTORS.items():
        if symbol.upper() in sec["stocks"]:
            return key, True
    key = YAHOO_SECTOR_TO_KEY.get(yahoo_sector or "")
    return (key, False) if key else (None, False)


def why_moved(symbol: str, exchange: str, ticker: str):
    stock = market.daily_history(ticker, "2y")["Close"]
    nifty = market.daily_history("^NSEI", "2y")["Close"].reindex(stock.index).ffill()
    s_ret, n_ret = stock.pct_change().dropna(), nifty.pct_change().reindex(stock.index).dropna()
    both = pd.concat([s_ret, n_ret], axis=1, join="inner").iloc[-121:-1]  # last ~6 months, excluding today
    beta = float(np.cov(both.iloc[:, 0], both.iloc[:, 1])[0, 1] / np.var(both.iloc[:, 1], ddof=1))
    typical = float(both.iloc[:, 0].std()) * 100  # a normal day's move, in %

    today = float(s_ret.iloc[-1]) * 100
    mkt = float(n_ret.iloc[-1]) * 100
    market_part = beta * mkt
    key, exact = sector_for(symbol, market.fundamentals(ticker).get("sector"))
    sector_part, sector_name = 0.0, None
    if key:
        sec = universe.SECTORS[key]
        sector_name = sec.get("index_name", f"Nifty {sec['name']}")
        try:
            sc = market.daily_history(sec["index"], "2y")["Close"]
            sector_part = (float(sc.iloc[-1] / sc.iloc[-2] - 1) * 100) - mkt  # sector's move beyond the market
        except LookupError:
            pass
    specific = today - market_part - sector_part

    cutoff = datetime.now(timezone.utc) - timedelta(hours=48)
    name = universe.name_for(symbol) or market.fundamentals(ticker).get("name") or symbol
    name = re.sub(r"\s+(Limited|Ltd\.?)$", "", name, flags=re.I)
    recent = [i for i in company_news(name)["items"] if datetime.fromisoformat(i["published"]) >= cutoff][:3]

    big = abs(specific) > max(1.5 * typical, 1.0)
    if abs(today) < 0.5 * typical:
        verdict = "A quiet day: the move is smaller than this stock’s usual daily swing."
    elif not big:
        verdict = "Mostly a market and sector move: the company-specific part is within its normal range."
    elif recent:
        verdict = "Mostly company-specific, and there is recent news about the company that may explain it."
    else:
        verdict = "Mostly company-specific with no company news in the last 48 hours: an unusual move worth checking."
    return {"date": stock.index[-1].strftime("%Y-%m-%d"), "today_pct": round(today, 2), "nifty_pct": round(mkt, 2),
            "beta": round(beta, 2), "typical_pct": round(typical, 2),
            "parts": {"market": round(market_part, 2), "sector": round(sector_part, 2), "company": round(specific, 2)},
            "sector": sector_name, "sector_exact": exact, "unusual": big, "verdict": verdict,
            "news": [{"title": i["title"], "source": i.get("source"), "link": i["link"], "sentiment": i.get("sentiment")}
                     for i in recent]}


# ==================== 3. unusual activity check ====================

def risk_check(symbol: str, ticker: str):
    df = market.daily_history(ticker, "2y")
    c, v = df["Close"], df["Volume"]
    ret = c.pct_change()
    fund = market.fundamentals(ticker)
    quote = market.quote(ticker)
    name = universe.name_for(symbol) or fund.get("name") or symbol
    name = re.sub(r"\s+(Limited|Ltd\.?)$", "", name, flags=re.I)
    news_3d = [i for i in company_news(name)["items"]
               if datetime.fromisoformat(i["published"]) >= datetime.now(timezone.utc) - timedelta(days=3)]

    vol_ratio = float(v.iloc[-1] / v.iloc[-21:-1].mean()) if v.iloc[-21:-1].mean() else 0.0
    month = float(c.iloc[-1] / c.iloc[-22] - 1) * 100 if len(c) > 22 else 0.0
    big_up_days = int((ret.iloc[-20:] >= 0.0475).sum())  # days close to a 5% upper circuit
    sma200 = c.rolling(200).mean().iloc[-1]
    above200 = float(c.iloc[-1] / sma200 - 1) * 100 if pd.notna(sma200) else None
    mcap = quote.get("market_cap")
    margin = fund.get("profit_margin")

    checks = [
        ("Volume spike", vol_ratio >= 3, f"Today’s volume is {vol_ratio:.1f}× its 20-day average.",
         "Sudden heavy trading is often the first sign of a coordinated push."),
        ("Spike without news", vol_ratio >= 3 and not news_3d,
         "No company news in the last 3 days." if not news_3d else f"{len(news_3d)} news stories in the last 3 days.",
         "Heavy buying with no reason in the news is a classic warning sign."),
        ("Sharp one-month run-up", month >= 40, f"{month:+.1f}% in about a month.".replace("-", "−"),
         "Very fast rises are often followed by equally fast falls."),
        ("Repeated near-circuit days", big_up_days >= 3, f"{big_up_days} days up 4.75% or more in the last 20 sessions.",
         "Many days hitting the upper limit can mean the price is being pushed."),
        ("Far above long-term average", above200 is not None and above200 >= 50,
         f"{above200:+.0f}% above the 200-day average.".replace("-", "−") if above200 is not None else "Not enough history.",
         "Prices stretched far from their long-term level can snap back."),
        ("Loss-making company", margin is not None and margin < 0,
         "Profit margin is negative." if margin is not None and margin < 0 else "The company is profitable or data is missing.",
         "A big rally in a loss-making company is a mismatch worth questioning."),
        ("Small company", mcap is not None and mcap < 5e10,
         f"Market cap about ₹{mcap / 1e7:,.0f} crore." if mcap else "Market cap not available.",
         "Small companies are easier to move with little money."),
    ]
    flags = [{"name": n, "flagged": bool(f), "detail": d, "why": w} for n, f, d, w in checks]
    count = sum(f["flagged"] for f in flags)
    level = "High" if count >= 3 else "Medium" if count >= 1 else "Low"
    return {"level": level, "flags_raised": count, "flags": flags,
            "note": "Based only on public price, volume, news and company data. It highlights unusual patterns; "
                    "it does not mean anyone has done anything wrong."}


# ==================== 4. macro ripple ====================

# Typical relationships between a macro driver and sectors / company groups. "up" = the driver rising usually
# helps this group, "down" = usually hurts it. Textbook links, not guarantees.
RIPPLES = {
    "crude": {"ticker": "BZ=F", "name": "Brent crude oil", "groups": [
        ("Oil marketing companies", ["BPCL", "IOC", "HINDPETRO"], "down", "fuel costs rise faster than prices"),
        ("Paints", ["ASIANPAINT", "BERGEPAINT"], "down", "crude-based raw materials get costlier"),
        ("Aviation", ["INDIGO"], "down", "jet fuel is the biggest cost"),
        ("Oil producers", ["ONGC", "OIL"], "up", "they sell crude at higher prices"),
    ]},
    "usdinr": {"ticker": "INR=X", "name": "US dollar vs rupee", "groups": [
        ("IT services", ["TCS", "INFY", "HCLTECH", "WIPRO", "TECHM"], "up", "dollar earnings are worth more rupees"),
        ("Pharma exporters", ["SUNPHARMA", "DRREDDY", "CIPLA"], "up", "export income rises in rupee terms"),
        ("Oil marketing companies", ["BPCL", "IOC", "HINDPETRO"], "down", "imported crude costs more"),
    ]},
}


def macro_ripple():
    symbols = tuple(sorted({s for d in RIPPLES.values() for _, syms, _, _ in d["groups"] for s in syms}))
    quotes = market.batch_quotes(symbols)
    drivers = []
    for key, d in RIPPLES.items():
        try:
            q = market.quote(d["ticker"])
        except LookupError:
            continue
        chg = q["change_pct"] or 0.0
        groups = []
        for label, syms, direction, why in d["groups"]:
            moves = [quotes[s]["change_pct"] for s in syms if s in quotes]
            avg = round(sum(moves) / len(moves), 2) if moves else None
            expected = ("up" if direction == "up" else "down") if chg > 0 else ("down" if direction == "up" else "up")
            matched = None if avg is None or abs(chg) < 0.3 else ((avg > 0) == (expected == "up"))
            groups.append({"group": label, "symbols": syms, "usually": direction, "why": why,
                           "expected_today": expected, "avg_change_pct": avg, "matched": matched})
        drivers.append({"key": key, "name": d["name"], "price": q["price"], "change_pct": chg,
                        "meaningful": abs(chg) >= 0.3, "groups": groups})
    return {"drivers": drivers, "note": "Typical relationships only. Many other things move these stocks on any day."}
