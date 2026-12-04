"""Backtest the Stock Health Score: do stocks with higher scores actually beat Nifty afterwards?

Run from the backend folder:   .venv/bin/python evaluate_health.py

Only the six price-based checks (trend, RSI, MACD, risk, volume, relative strength) can be rebuilt
for past dates. Valuation, financial health and news need point-in-time history that free sources
don't provide, so they are left out of this test and the report says so.

Method:
- Recompute the six checks for every stock on every trading day, with exactly the same rules as app/health.py.
- Every 20 trading days (so the 20-day outcomes don't overlap), record each stock's score and its return
  over the next 20 trading days minus Nifty 50's (its "excess return").
- Report the average excess return and the share of stocks that beat Nifty in each score band, and the
  information coefficient (IC): the rank correlation between score and next-month excess return,
  averaged over all dates. IC = 0 means no ranking skill; small positive values (0.02–0.05) are typical
  of a useful signal.
Results are saved to models/health_eval.json for the app's "How we test" page.
"""
import json
import os
from datetime import datetime

import numpy as np
import pandas as pd
import yfinance as yf

from app import indicators as ind
from app.predict import MODEL_DIR
from app.universe import TRAIN_UNIVERSE

HORIZON = 20  # trading days, about one month
BANDS = [(80, 101, "Strong (80–100)"), (60, 80, "Good (60–79)"), (40, 60, "Neutral (40–59)"), (0, 40, "Weak (0–39)")]


def price_checks(df: pd.DataFrame, nifty: pd.Series) -> pd.Series:
    """The six price-based checks of app/health.py, computed for every date at once. Returns the score (0–100)."""
    c, vol = df["Close"], df["Volume"]
    n = nifty.reindex(c.index).ffill()
    s50, s200 = ind.sma(c, 50), ind.sma(c, 200)
    trend = np.select([(c > s50) & (c > s200) & (s50 > s200), (c > s50) & (c > s200), c > s200, c > s50],
                      [9, 7, 6, 4], 2).astype(float)
    trend[s200.isna().values] = np.nan

    r = ind.rsi(c)
    rsi = np.select([r > 70, r >= 60, r >= 40, r >= 30], [4, 8, 7, 5], 3).astype(float)

    line, signal, hist = ind.macd(c)
    rising = hist > hist.shift(1)
    macd = np.where(line > signal, np.where(rising, 8, 7), np.where(rising, 5, 3)).astype(float)

    ratio = ind.volatility(c, 30) / ind.volatility(n, 30)
    risk = np.select([ratio <= 1, ratio <= 1.5, ratio <= 2], [8, 6, 4], 2).astype(float)

    vr = vol.rolling(5).mean() / vol.rolling(50).mean()
    up = c > c.shift(5)
    volume = np.select([(vr > 1.2) & up, vr > 1.2], [8, 3], 6).astype(float)

    diff = (c / c.shift(63) - 1) - (n / n.shift(63) - 1)
    rel = np.select([diff > 0.05, diff > 0, diff > -0.05], [9, 7, 4], 2).astype(float)

    checks = np.vstack([trend, rsi, macd, risk, volume, rel])
    return pd.Series(np.nanmean(checks, axis=0) * 10, index=c.index)


def main():
    tickers = [f"{s}.NS" for s in TRAIN_UNIVERSE]
    raw = yf.download(tickers + ["^NSEI"], period="10y", interval="1d", auto_adjust=False,
                      group_by="ticker", progress=False, threads=True)
    nifty = raw["^NSEI"]["Close"].dropna()
    rows = []
    for t in tickers:
        try:
            df = raw[t][["Close", "Volume"]].dropna(subset=["Close"])
        except KeyError:
            continue
        if len(df) < 400:
            continue
        score = price_checks(df, nifty)
        n = nifty.reindex(df.index).ffill()
        excess = (df["Close"].shift(-HORIZON) / df["Close"] - 1) - (n.shift(-HORIZON) / n - 1)
        rows.append(pd.DataFrame({"date": df.index, "symbol": t, "score": score.values, "excess": excess.values}))
    data = pd.concat(rows).dropna()
    data = data[data["date"] >= data["date"].min() + pd.Timedelta(days=300)]  # skip the 200-day warm-up

    # one snapshot every HORIZON trading days, so outcomes don't overlap
    dates = sorted(data["date"].unique())[::HORIZON]
    snap = data[data["date"].isin(dates)]

    bands = []
    for lo, hi, label in BANDS:
        b = snap[(snap["score"] >= lo) & (snap["score"] < hi)]
        if len(b):
            bands.append({"band": label, "count": int(len(b)),
                          "avg_excess_pct": round(float(b["excess"].mean()) * 100, 2),
                          "beat_nifty_pct": round(float((b["excess"] > 0).mean()) * 100, 1)})

    ics = snap.groupby("date").apply(lambda g: g["score"].corr(g["excess"], method="spearman"), include_groups=False).dropna()
    result = {
        "evaluated_on": datetime.now().strftime("%Y-%m-%d"),
        "period": f"{snap['date'].min():%Y-%m-%d} to {snap['date'].max():%Y-%m-%d}",
        "stocks": int(snap["symbol"].nunique()), "snapshots": int(len(dates)), "observations": int(len(snap)),
        "horizon_days": HORIZON, "checks_tested": ["Trend", "Momentum (RSI)", "MACD", "Risk", "Volume", "Relative strength"],
        "bands": bands,
        "ic_mean": round(float(ics.mean()), 4),
        "ic_positive_pct": round(float((ics > 0).mean()) * 100, 1),
        "ic_t_stat": round(float(ics.mean() / ics.std() * np.sqrt(len(ics))), 2),
    }
    print(json.dumps(result, indent=2))
    os.makedirs(MODEL_DIR, exist_ok=True)
    with open(os.path.join(MODEL_DIR, "health_eval.json"), "w") as fh:
        json.dump(result, fh, indent=2)


if __name__ == "__main__":
    main()
