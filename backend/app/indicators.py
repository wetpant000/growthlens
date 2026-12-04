"""Technical indicators, computed from a pandas Series of closing prices."""
import numpy as np
import pandas as pd


def sma(close: pd.Series, n: int) -> pd.Series:
    return close.rolling(n).mean()


def ema(close: pd.Series, n: int) -> pd.Series:
    return close.ewm(span=n, adjust=False).mean()


def rsi(close: pd.Series, n: int = 14) -> pd.Series:
    """Wilder's RSI: average gain vs average loss over n days, scaled to 0-100."""
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean()
    rs = gain / loss.replace(0, np.nan)
    return 100 - 100 / (1 + rs)


def macd(close: pd.Series):
    """MACD line = EMA12 - EMA26, signal = EMA9 of MACD, histogram = the gap between them."""
    line = ema(close, 12) - ema(close, 26)
    signal = line.ewm(span=9, adjust=False).mean()
    return line, signal, line - signal


def volatility(close: pd.Series, n: int = 30) -> pd.Series:
    """Annualised volatility: std-dev of daily returns x sqrt(252 trading days)."""
    return close.pct_change().rolling(n).std() * np.sqrt(252)
