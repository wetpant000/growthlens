"""Company news from Google News RSS (free, no API key) scored with FinBERT.

FinBERT is a BERT model trained on financial text. It runs locally on the CPU; the first
call downloads it (~440 MB) and later calls reuse it.
"""
import os
import threading
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import quote_plus

import feedparser
import pandas as pd

from .market import IST, cached

_pipe = None
_pipe_lock = threading.Lock()
# Set GROWTHLENS_FINBERT=0 on small servers (FinBERT needs ~500 MB of RAM); news then shows without sentiment.
FINBERT_ENABLED = os.environ.get("GROWTHLENS_FINBERT", "1") != "0"


def load_sentiment_model():
    global _pipe
    if not FINBERT_ENABLED:
        raise RuntimeError("FinBERT is switched off on this server")
    with _pipe_lock:
        if _pipe is None:
            from transformers import pipeline
            _pipe = pipeline("text-classification", model="ProsusAI/finbert", top_k=None)
    return _pipe


def score(headlines):
    """Returns one score per headline from -1 (negative) to +1 (positive), plus its label."""
    results = load_sentiment_model()(headlines, truncation=True, batch_size=16)
    out = []
    for res in results:
        probs = {r["label"].lower(): r["score"] for r in res}
        label = max(probs, key=probs.get)
        out.append({"label": label, "score": round(probs.get("positive", 0) - probs.get("negative", 0), 3)})
    return out


def company_news(company: str, days: int = 14, limit: int = 15):
    return _safe_news(f'"{company}"', days, limit)


# Market-wide headlines for the Market News page
MARKET_TOPICS = {
    "market": "Sensex OR Nifty stock market",
    "economy": "RBI OR inflation OR GDP India economy",
    "global": "US Fed OR crude oil OR global markets India",
    "ipo": "IPO NSE BSE listing",
}


def market_news(topic: str = "market"):
    return _safe_news(MARKET_TOPICS[topic], 2, 20)


def _safe_news(query: str, days: int, limit: int):
    try:
        return _news(query, days, limit)
    except LookupError:  # feed empty or blocked: answer "no news" without caching it
        return {"items": [], "sentiment_available": True, "average_sentiment": None}


@cached(15 * 60)
def _news(query: str, days: int, limit: int):
    url = ("https://news.google.com/rss/search?q="
           + quote_plus(f'{query} when:{days}d') + "&hl=en-IN&gl=IN&ceid=IN:en")
    feed = feedparser.parse(url)
    if not feed.entries:
        raise LookupError("Empty news feed")  # raising skips the cache, so the next request retries
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    items, seen = [], set()
    for e in feed.entries:
        # Google News titles end with " - Source"; split it off and skip duplicate stories
        title, _, source = e.get("title", "").rpartition(" - ")
        title = title or e.get("title", "")
        if not title or title.lower() in seen:
            continue
        try:
            published = parsedate_to_datetime(e.get("published"))
        except (TypeError, ValueError):
            continue
        if published < cutoff:
            continue
        seen.add(title.lower())
        items.append({"title": title, "source": source or None, "link": e.get("link"),
                      "published": published.isoformat()})
    items.sort(key=lambda x: x["published"], reverse=True)
    items = items[:limit]

    sentiment_available = True
    if items:
        try:
            for item, s in zip(items, score([i["title"] for i in items])):
                item["sentiment"], item["sentiment_score"] = s["label"], s["score"]
        except Exception:
            sentiment_available = False
    scores = [i["sentiment_score"] for i in items if "sentiment_score" in i]
    return {"items": items, "sentiment_available": sentiment_available,
            "average_sentiment": round(sum(scores) / len(scores), 3) if scores else None}


# ---------- how the news lined up with the stock's price ----------

def _sign(x, digits=1):
    """Signed number with a true minus (U+2212)."""
    return f"{'+' if x >= 0 else '−'}{abs(x):.{digits}f}"


def _session_for(published_iso: str, index: pd.DatetimeIndex):
    """Position of the first trading session a story could affect: the same day if published
    before the 3:30 pm IST close, otherwise the next trading day. None if that session hasn't happened yet."""
    t = datetime.fromisoformat(published_iso).astimezone(IST)
    day = pd.Timestamp(t.date())
    if (t.hour, t.minute) > (15, 30):
        day += pd.Timedelta(days=1)
    pos = int(index.searchsorted(day))
    return pos if 0 < pos < len(index) else None


def add_impact(news: dict, stock: pd.DataFrame, nifty: pd.Series) -> dict:
    """Adds each story's price reaction (stock move and move vs Nifty on its session)
    and a plain-language summary built from FinBERT sentiment and those price moves."""
    close = stock["Close"]
    nifty = nifty.reindex(close.index).ffill()
    s_ret, n_ret = close.pct_change(), nifty.pct_change()
    items = []
    for it in news["items"]:
        it = dict(it)  # the cached news must not be modified
        pos = _session_for(it["published"], close.index)
        it["reaction"] = None if pos is None else {
            "date": close.index[pos].strftime("%Y-%m-%d"),
            "stock_pct": round(float(s_ret.iloc[pos]) * 100, 2),
            "vs_nifty": round(float(s_ret.iloc[pos] - n_ret.iloc[pos]) * 100, 2),
        }
        items.append(it)
    return {**news, "items": items, "summary": _summary(items, close, nifty)}


def _summary(items, close, nifty):
    if not items:
        return None
    counts = {k: sum(i.get("sentiment") == k for i in items) for k in ("positive", "negative", "neutral")}
    scores = [i["sentiment_score"] for i in items if "sentiment_score" in i]
    avg = sum(scores) / len(scores) if scores else 0
    mood = "mostly positive" if avg > 0.15 else "mostly negative" if avg < -0.15 else "mixed"
    text = [f"{len(items)} stories in the last two weeks: {counts['positive']} positive, {counts['negative']} negative "
            f"and {counts['neutral']} neutral, so coverage was {mood}."]

    reacted = [i for i in items if i["reaction"]]
    stock_chg = nifty_chg = None
    if reacted:
        first = min(i["reaction"]["date"] for i in reacted)
        start = close.index.get_loc(pd.Timestamp(first)) - 1  # the close before the first story's session
        stock_chg = float(close.iloc[-1] / close.iloc[start] - 1) * 100
        nifty_chg = float(nifty.iloc[-1] / nifty.iloc[start] - 1) * 100
        rel = stock_chg - nifty_chg
        since = pd.Timestamp(first).strftime("%-d %b")
        text.append(f"Since {since}, the stock moved {_sign(stock_chg)}% while Nifty moved {_sign(nifty_chg)}%, "
                    f"so it {'beat' if rel >= 0 else 'trailed'} the market by {abs(rel):.1f} percentage points.")
        # same-day ties go to the story with the clearest sentiment, not a neutral market wrap
        big = max(reacted, key=lambda i: (abs(i["reaction"]["vs_nifty"]), abs(i.get("sentiment_score", 0))))
        r = big["reaction"]
        text.append(f"The biggest move against the market came on {pd.Timestamp(r['date']).strftime('%-d %b')} "
                    f"({_sign(r['stock_pct'])}%, {_sign(r['vs_nifty'])} points vs Nifty), the first session after “{big['title']}” was published.")
        if mood == "mostly positive" and rel > 1:
            text.append("Positive coverage and a market-beating price point the same way.")
        elif mood == "mostly positive" and rel < -1:
            text.append("Despite mostly positive news, the stock lagged the market, so wider market or sector factors "
                        "probably mattered more than these stories.")
        elif mood == "mostly negative" and rel < -1:
            text.append("Negative coverage and an underperforming price point the same way.")
        elif mood == "mostly negative" and rel > 1:
            text.append("The stock held up better than the market despite negative coverage, which suggests the news "
                        "was already expected or seen as minor.")
        else:
            text.append("The stock moved close to the market overall, so these stories had little visible effect on its price.")
    return {"text": text, **counts, "stock_change": round(stock_chg, 2) if stock_chg is not None else None,
            "nifty_change": round(nifty_chg, 2) if nifty_chg is not None else None}
