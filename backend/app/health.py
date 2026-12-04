"""Stock Health Score: nine simple checks, each scored 0-10, combined into a score out of 100.

Checks without data (for example no P/E for a loss-making company) are skipped and the
total is averaged over the checks that are available.
"""
import pandas as pd

from . import indicators as ind


def _check(name, score, value, explanation):
    return {"name": name, "score": score, "value": value, "explanation": explanation}


def trend(c):
    s50, s200 = ind.sma(c, 50).iloc[-1], ind.sma(c, 200).iloc[-1]
    if pd.isna(s200):
        return _check("Trend", None, None, "Needs at least 200 days of prices.")
    p = c.iloc[-1]
    if p > s50 and p > s200 and s50 > s200:
        return _check("Trend", 9, "Above 50 & 200-day averages", "Strong uptrend: price above both averages.")
    if p > s50 and p > s200:
        return _check("Trend", 7, "Above both averages; 50-day still below 200-day",
                      "Recovering: price is above both averages and the trend is turning up.")
    if p > s200:
        return _check("Trend", 6, "Above 200-day, below 50-day", "Long-term uptrend, but short-term weakness.")
    if p > s50:
        return _check("Trend", 4, "Above 50-day, below 200-day", "Short-term bounce inside a long-term downtrend.")
    return _check("Trend", 2, "Below 50 & 200-day averages", "Downtrend: price below both averages.")


def momentum(c):
    r = ind.rsi(c).iloc[-1]
    if r > 70:
        s, e = 4, "Overbought: the stock has risen fast and may cool off."
    elif r >= 60:
        s, e = 8, "Strong momentum without being overbought."
    elif r >= 40:
        s, e = 7, "Healthy, balanced momentum."
    elif r >= 30:
        s, e = 5, "Weak momentum."
    else:
        s, e = 3, "Oversold: heavy recent selling."
    return _check("Momentum (RSI)", s, f"RSI {r:.0f}", e)


def macd_check(c):
    line, signal, hist = ind.macd(c)
    rising = hist.iloc[-1] > hist.iloc[-2]
    if line.iloc[-1] > signal.iloc[-1]:
        return _check("MACD", 8 if rising else 7, "MACD above signal",
                      "Momentum is improving" + (" and strengthening." if rising else "."))
    return _check("MACD", 5 if rising else 3, "MACD below signal",
                  "Momentum is weak" + (", but starting to recover." if rising else " and still fading."))


def risk(c, nifty):
    v, nv = ind.volatility(c, 30).iloc[-1], ind.volatility(nifty, 30).iloc[-1]
    ratio = v / nv
    s = 8 if ratio <= 1 else 6 if ratio <= 1.5 else 4 if ratio <= 2 else 2
    level = "Low" if s == 8 else "Medium" if s >= 4 else "High"
    return _check("Risk", s, f"{v * 100:.0f}% yearly volatility ({ratio:.1f}x Nifty)",
                  f"{level} risk compared with the overall market.")


def volume(stock):
    c, vol = stock["Close"], stock["Volume"]
    ratio = vol.iloc[-5:].mean() / vol.iloc[-50:].mean()
    up = c.iloc[-1] > c.iloc[-6]
    if ratio > 1.2 and up:
        s, e = 8, "Higher-than-usual volume while the price rises: real buying interest."
    elif ratio > 1.2:
        s, e = 3, "Higher-than-usual volume while the price falls: heavy selling."
    else:
        s, e = 6, "Normal trading activity."
    return _check("Volume", s, f"{ratio:.1f}x normal volume", e)


def relative_strength(c, nifty):
    nifty = nifty.reindex(c.index).ffill()
    diff = (c.iloc[-1] / c.iloc[-64] - 1) - (nifty.iloc[-1] / nifty.iloc[-64] - 1)
    s = 9 if diff > 0.05 else 7 if diff > 0 else 4 if diff > -0.05 else 2
    return _check("Relative strength", s, f"{diff * 100:+.1f}% vs Nifty (3 months)",
                  "Beating the market." if diff > 0 else "Lagging the market.")


def valuation(f):
    pe = f.get("pe")
    if pe is None or pe <= 0:
        return _check("Valuation", None, None, "P/E not available (or the company made a loss).")
    s = 8 if pe < 15 else 7 if pe < 25 else 5 if pe < 40 else 3 if pe < 60 else 2
    word = "cheap" if s >= 8 else "reasonable" if s >= 7 else "moderately expensive" if s >= 5 else "expensive"
    return _check("Valuation", s, f"P/E {pe:.1f}",
                  f"Looks {word} on a rough P/E band. Sector comparison is not included yet.")


def financial_health(f):
    tests = {
        "ROE above 15%": (f.get("roe") or 0) > 0.15 if f.get("roe") is not None else None,
        "Debt below equity": f["debt_to_equity"] < 1 if f.get("debt_to_equity") is not None else None,
        "Profits growing": f["earnings_growth"] > 0 if f.get("earnings_growth") is not None else None,
        "Profitable": f["profit_margin"] > 0 if f.get("profit_margin") is not None else None,
    }
    known = {k: v for k, v in tests.items() if v is not None}
    if not known:
        return _check("Financial health", None, None, "Company financials not available.")
    passed = [k for k, v in known.items() if v]
    return _check("Financial health", round(10 * len(passed) / len(known)), f"{len(passed)}/{len(known)} tests passed",
                  "Passed: " + (", ".join(passed) if passed else "none") + ".")


def news_sentiment(avg):
    if avg is None:
        return _check("News sentiment", None, None, "No recent news found.")
    s = round((avg + 1) * 5)  # -1..+1 -> 0..10
    mood = "positive" if avg > 0.15 else "negative" if avg < -0.15 else "mixed or neutral"
    return _check("News sentiment", s, f"{avg:+.2f} average", f"Recent news is mostly {mood}.")


def health_score(stock, nifty, fund, news_avg):
    c = stock["Close"]
    checks = [trend(c), momentum(c), macd_check(c), risk(c, nifty), volume(stock),
              relative_strength(c, nifty), valuation(fund), financial_health(fund), news_sentiment(news_avg)]
    scored = [x["score"] for x in checks if x["score"] is not None]
    total = round(sum(scored) / len(scored) * 10) if scored else None
    band = None if total is None else "Strong" if total >= 80 else "Good" if total >= 60 else \
        "Neutral" if total >= 40 else "Weak"
    return {"score": total, "band": band, "checks": checks, "checks_used": len(scored)}
