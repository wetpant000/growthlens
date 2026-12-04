"""Train the 5-day prediction models and measure them honestly.

Run from the backend folder:   .venv/bin/python train_model.py

1. Download ~10 years of daily prices for ~48 large NSE stocks, plus Nifty 50 and India VIX.
2. Build features with app.predict.build_features (the same code the live app uses).
3. Time-based split: the last 12 months are the TEST period. Training stops a week before
   it (an "embargo"), so no 5-day target overlaps the test period.
4. Report test accuracy and AUC against the "always predict up" baseline, plus how often
   the 80% price range actually contained the outcome.
5. Retrain on all data and save the models to models/ for the app.
"""
import json
import os
from datetime import datetime

import lightgbm as lgb
import numpy as np
import pandas as pd
import yfinance as yf

from app.predict import FEATURES, MODEL_DIR, build_features
from app.universe import TRAIN_UNIVERSE

PARAMS = {"learning_rate": 0.03, "num_leaves": 15, "min_data_in_leaf": 300, "feature_fraction": 0.8,
          "bagging_fraction": 0.8, "bagging_freq": 1, "lambda_l2": 1.0, "verbose": -1, "seed": 42}


def auc(y, p):
    """Area under the ROC curve via the rank formula: 0.5 = random, 1.0 = perfect ranking."""
    ranks = pd.Series(p).rank().values
    pos = y == 1
    n_pos, n_neg = pos.sum(), (~pos).sum()
    return (ranks[pos].sum() - n_pos * (n_pos + 1) / 2) / (n_pos * n_neg)


def load_data():
    tickers = [f"{s}.NS" for s in TRAIN_UNIVERSE]
    raw = yf.download(tickers + ["^NSEI", "^INDIAVIX"], period="10y", interval="1d",
                      auto_adjust=False, group_by="ticker", progress=False, threads=True)
    nifty = raw["^NSEI"]["Close"].dropna()
    vix = raw["^INDIAVIX"]["Close"].dropna()
    frames = []
    for t in tickers:
        try:
            df = raw[t][["Open", "High", "Low", "Close", "Volume"]].dropna(subset=["Close"])
        except KeyError:
            continue
        if len(df) < 400:
            print(f"  skipping {t}: only {len(df)} days")
            continue
        f = build_features(df, nifty, vix)
        f["symbol"] = t
        frames.append(f)
    data = pd.concat(frames)
    data.index.name = "date"
    data = data.reset_index().dropna(subset=FEATURES + ["fwd_ret"])
    print(f"Rows: {len(data):,} from {data['symbol'].nunique()} stocks, "
          f"{data['date'].min():%Y-%m-%d} to {data['date'].max():%Y-%m-%d}")
    return data


def fit(train, valid, objective, label, extra=None):
    params = {**PARAMS, "objective": objective, **(extra or {})}
    dtrain = lgb.Dataset(train[FEATURES], label[0])
    dvalid = lgb.Dataset(valid[FEATURES], label[1])
    return lgb.train(params, dtrain, num_boost_round=2000, valid_sets=[dvalid],
                     callbacks=[lgb.early_stopping(100, verbose=False)])


def main():
    data = load_data()
    data["up"] = (data["fwd_ret"] > 0).astype(int)

    test_start = data["date"].max() - pd.Timedelta(days=365)
    embargo = pd.Timedelta(days=10)  # > 5 trading days, so training targets never reach into the test year
    trainval = data[data["date"] < test_start - embargo]
    test = data[data["date"] >= test_start]
    val_start = trainval["date"].quantile(0.8)  # last 20% of the training years tunes early stopping
    train = trainval[trainval["date"] < val_start - embargo]
    valid = trainval[trainval["date"] >= val_start]

    direction = fit(train, valid, "binary", (train["up"], valid["up"]), {"metric": "binary_logloss"})
    q10 = fit(train, valid, "quantile", (train["fwd_ret"], valid["fwd_ret"]), {"alpha": 0.1})
    q90 = fit(train, valid, "quantile", (train["fwd_ret"], valid["fwd_ret"]), {"alpha": 0.9})

    p = direction.predict(test[FEATURES])
    y = test["up"].values
    lo, hi = q10.predict(test[FEATURES]), q90.predict(test[FEATURES])
    metrics = {
        "trained_on": datetime.now().strftime("%Y-%m-%d"),
        "test_period": f"{test['date'].min():%Y-%m-%d} to {test['date'].max():%Y-%m-%d}",
        "test_rows": int(len(test)),
        "accuracy": round(float(((p >= 0.5) == y).mean()), 4),
        "baseline_always_up": round(float(y.mean()), 4),
        "auc": round(float(auc(y, p)), 4),
        "range_coverage": round(float(((test["fwd_ret"] >= lo) & (test["fwd_ret"] <= hi)).mean()), 4),
        "stocks": int(data["symbol"].nunique()),
    }
    print(json.dumps(metrics, indent=2))

    # Final models: same settings, trained on everything, with the number of trees found above.
    os.makedirs(MODEL_DIR, exist_ok=True)
    for name, model, objective, target, extra in [
        ("direction", direction, "binary", "up", {}),
        ("q10", q10, "quantile", "fwd_ret", {"alpha": 0.1}),
        ("q90", q90, "quantile", "fwd_ret", {"alpha": 0.9}),
    ]:
        final = lgb.train({**PARAMS, "objective": objective, **extra},
                          lgb.Dataset(data[FEATURES], data[target]),
                          num_boost_round=max(model.best_iteration, 50))
        final.save_model(os.path.join(MODEL_DIR, f"{name}.txt"))
    with open(os.path.join(MODEL_DIR, "metrics.json"), "w") as fh:
        json.dump(metrics, fh, indent=2)
    print(f"Saved models to {MODEL_DIR}")


if __name__ == "__main__":
    main()
