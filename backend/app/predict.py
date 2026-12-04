"""5-day prediction: probability the price is higher in 5 trading days, a likely price range,
and the main reasons behind the prediction.

The same build_features() is used for training (train_model.py) and for live predictions,
so the model always sees inputs calculated the same way. Every feature uses only data
up to that day; only the training target looks forward.
"""
import json
import os

import lightgbm as lgb
import numpy as np
import pandas as pd

from . import indicators as ind
from .db import BASE_DIR

MODEL_DIR = os.path.join(BASE_DIR, "models")
HORIZON = 5  # trading days ahead

FEATURES = ["ret_1", "ret_5", "ret_20", "ret_60", "dist_sma20", "dist_sma50", "dist_sma200", "rsi14",
            "macd_hist_pct", "vol_20", "vol_ratio", "range_pos_52w", "nifty_ret_5", "nifty_ret_20",
            "rs_20", "vix", "vix_chg_5"]

# Plain-language names used when explaining a prediction.
LABELS = {
    "ret_1": "yesterday's move", "ret_5": "last week's return", "ret_20": "1-month return",
    "ret_60": "3-month return", "dist_sma20": "distance from 20-day average",
    "dist_sma50": "distance from 50-day average", "dist_sma200": "distance from 200-day average",
    "rsi14": "RSI (momentum)", "macd_hist_pct": "MACD momentum", "vol_20": "recent volatility",
    "vol_ratio": "trading volume vs normal", "range_pos_52w": "position in 52-week range",
    "nifty_ret_5": "Nifty's last week", "nifty_ret_20": "Nifty's last month",
    "rs_20": "1-month strength vs Nifty", "vix": "India VIX (market fear)", "vix_chg_5": "change in India VIX",
}
PCT_FEATURES = {f for f in FEATURES if f not in ("rsi14", "vix", "vol_ratio", "range_pos_52w")}


def build_features(stock: pd.DataFrame, nifty: pd.Series, vix: pd.Series) -> pd.DataFrame:
    c = stock["Close"]
    nifty = nifty.reindex(c.index).ffill()
    vix = vix.reindex(c.index).ffill()
    _, _, hist = ind.macd(c)
    low52, high52 = c.rolling(252, min_periods=120).min(), c.rolling(252, min_periods=120).max()
    f = pd.DataFrame(index=c.index)
    for n in (1, 5, 20, 60):
        f[f"ret_{n}"] = c.pct_change(n)
    for n in (20, 50, 200):
        f[f"dist_sma{n}"] = c / ind.sma(c, n) - 1
    f["rsi14"] = ind.rsi(c)
    f["macd_hist_pct"] = hist / c
    f["vol_20"] = ind.volatility(c, 20)
    f["vol_ratio"] = stock["Volume"].rolling(5).mean() / stock["Volume"].rolling(50).mean()
    f["range_pos_52w"] = (c - low52) / (high52 - low52)
    f["nifty_ret_5"], f["nifty_ret_20"] = nifty.pct_change(5), nifty.pct_change(20)
    f["rs_20"] = f["ret_20"] - f["nifty_ret_20"]
    f["vix"], f["vix_chg_5"] = vix, vix.pct_change(5)
    f["fwd_ret"] = c.shift(-HORIZON) / c - 1  # target only: the future 5-day return
    return f.replace([np.inf, -np.inf], np.nan)


_models = None


def load_models():
    global _models
    if _models is None:
        paths = {k: os.path.join(MODEL_DIR, f"{k}.txt") for k in ("direction", "q10", "q90")}
        if not all(os.path.exists(p) for p in paths.values()):
            return None
        _models = {k: lgb.Booster(model_file=p) for k, p in paths.items()}
        with open(os.path.join(MODEL_DIR, "metrics.json")) as fh:
            _models["metrics"] = json.load(fh)
    return _models


def _describe(feature, value):
    if feature in PCT_FEATURES:
        return f"{value * 100:+.1f}%".replace("-", "−")  # true minus, same width as +
    if feature == "vol_ratio":
        return f"{value:.1f}x normal"
    if feature == "range_pos_52w":
        return f"{value * 100:.0f}% of the way from low to high"
    return f"{value:.1f}"


def predict(stock: pd.DataFrame, nifty: pd.Series, vix: pd.Series):
    models = load_models()
    if models is None:
        return {"available": False, "reason": "Model not trained yet. Run: python train_model.py"}
    feats = build_features(stock, nifty, vix)
    row = feats[FEATURES].iloc[[-1]]
    if row.isna().any(axis=1).iloc[0]:
        return {"available": False, "reason": "Not enough price history for this stock (needs about 1 year)."}
    prob_up = float(models["direction"].predict(row)[0])
    q10, q90 = float(models["q10"].predict(row)[0]), float(models["q90"].predict(row)[0])
    last = float(stock["Close"].iloc[-1])

    # pred_contrib gives each feature's push on this prediction (SHAP values); the last column is the baseline.
    contrib = models["direction"].predict(row, pred_contrib=True)[0][:-1]
    order = np.argsort(-np.abs(contrib))[:4]
    reasons = [{"feature": LABELS[FEATURES[i]], "value": _describe(FEATURES[i], float(row.iloc[0, i])),
                "effect": "up" if contrib[i] > 0 else "down", "strength": round(float(abs(contrib[i])), 3)}
               for i in order]

    direction = "up" if prob_up >= 0.5 else "down"
    confidence = max(prob_up, 1 - prob_up)
    return {
        "available": True, "horizon_days": HORIZON, "as_of": stock.index[-1].strftime("%Y-%m-%d"),
        "direction": direction, "prob_up": round(prob_up, 3),
        "confidence_label": "low" if confidence < 0.55 else "moderate" if confidence < 0.6 else "higher",
        "range": {"low": round(last * (1 + q10), 2), "high": round(last * (1 + q90), 2), "coverage": "80%"},
        "last_close": round(last, 2), "reasons": reasons, "model_metrics": models["metrics"],
    }
