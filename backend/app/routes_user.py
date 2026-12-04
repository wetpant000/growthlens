"""Logged-in features: smart alerts and notifications, the weekly report card, and the paper (practice) portfolio."""
import threading
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import market, universe
from .auth import current_user
from .db import Alert, Notification, PaperAccount, PaperTrade, SessionLocal, User, WatchlistItem, get_db

router = APIRouter(prefix="/api")
START_CASH = 100_000.0
KINDS = ("price_above", "price_below", "volume_spike", "health_change")


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _ticker(symbol: str, exchange: str) -> str:
    from .main import ticker_for  # validates the symbol; imported late to avoid a circular import
    return ticker_for(symbol, exchange)


def _health_band(symbol: str, exchange: str):
    from .main import health
    return health(symbol, exchange).get("band")


# ==================== smart alerts ====================
class AlertIn(BaseModel):
    symbol: str
    exchange: str = "NSE"
    kind: str
    threshold: float | None = Field(default=None, gt=0)


@router.get("/alerts")
def list_alerts(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Alert).where(Alert.user_id == user.id).order_by(Alert.created_at.desc())).all()
    return [{"id": a.id, "symbol": a.symbol, "exchange": a.exchange, "kind": a.kind, "threshold": a.threshold,
             "active": a.active, "triggered_at": a.triggered_at.isoformat() if a.triggered_at else None} for a in rows]


@router.post("/alerts", status_code=201)
def create_alert(body: AlertIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if body.kind not in KINDS:
        raise HTTPException(400, f"kind must be one of {KINDS}")
    t = _ticker(body.symbol, body.exchange)
    threshold = body.threshold
    if body.kind in ("price_above", "price_below") and threshold is None:
        raise HTTPException(400, "Enter a price for this alert")
    if body.kind == "volume_spike":
        threshold = threshold or 2.0
    last = None
    if body.kind == "health_change":
        last = _health_band(body.symbol.upper(), body.exchange)
    if len(db.scalars(select(Alert.id).where(Alert.user_id == user.id, Alert.active.is_(True))).all()) >= 50:
        raise HTTPException(400, "You can have up to 50 active alerts")
    market.quote(t)  # fails early for unknown symbols
    a = Alert(user_id=user.id, symbol=body.symbol.upper(), exchange=body.exchange, kind=body.kind,
              threshold=threshold, last_value=last)
    db.add(a)
    db.commit()
    return {"id": a.id}


@router.delete("/alerts/{alert_id}")
def delete_alert(alert_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(Alert).where(Alert.id == alert_id, Alert.user_id == user.id))
    db.commit()
    return {"ok": True}


@router.get("/notifications")
def notifications(user: User = Depends(current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id)
                      .order_by(Notification.created_at.desc()).limit(50)).all()
    return {"unread": sum(not n.read for n in rows),
            "items": [{"id": n.id, "title": n.title, "body": n.body, "link": n.link, "read": n.read,
                       "created_at": n.created_at.isoformat() + "Z"} for n in rows]}


@router.post("/notifications/read")
def mark_read(user: User = Depends(current_user), db: Session = Depends(get_db)):
    for n in db.scalars(select(Notification).where(Notification.user_id == user.id, Notification.read.is_(False))):
        n.read = True
    db.commit()
    return {"ok": True}


def _notify(db, a: Alert, title: str, body: str):
    db.add(Notification(user_id=a.user_id, title=title, body=body,
                        link=f"/stock/{a.symbol}" + ("?exchange=BSE" if a.exchange == "BSE" else "")))


def check_alerts_once():
    """One pass over every active alert. Runs in the background every minute."""
    db = SessionLocal()
    try:
        alerts = db.scalars(select(Alert).where(Alert.active.is_(True))).all()
        nse_volume = sorted({a.symbol for a in alerts if a.kind == "volume_spike" and a.exchange == "NSE"})
        vol = market.batch_quotes(tuple(nse_volume)) if nse_volume else {}
        today = _now().date()
        for a in alerts:
            try:
                if a.kind in ("price_above", "price_below"):
                    price = market.quote(market.yahoo_symbol(a.symbol, a.exchange))["price"]
                    hit = price >= a.threshold if a.kind == "price_above" else price <= a.threshold
                    if hit:
                        word = "above" if a.kind == "price_above" else "below"
                        _notify(db, a, f"{a.symbol} is {word} ₹{a.threshold:,.2f}",
                                f"{a.symbol} ({a.exchange}) is now ₹{price:,.2f}. This alert is now switched off.")
                        a.active, a.triggered_at = False, _now()  # one-shot
                elif a.kind == "volume_spike":
                    q = vol.get(a.symbol)
                    if q and q.get("volume_ratio") and q["volume_ratio"] >= a.threshold and \
                            (a.triggered_at is None or a.triggered_at.date() != today):
                        _notify(db, a, f"{a.symbol}: unusual trading volume",
                                f"Volume today is {q['volume_ratio']}× its 20-day average "
                                f"(price {q['change_pct']:+.2f}%).".replace("-", "−"))
                        a.triggered_at = _now()  # at most once a day
                elif a.kind == "health_change":
                    if a.triggered_at and (_now() - a.triggered_at).total_seconds() < 1800:
                        continue  # health is heavier to compute: check every 30 minutes
                    band = _health_band(a.symbol, a.exchange)
                    if band and a.last_value and band != a.last_value:
                        _notify(db, a, f"{a.symbol}: Health Score is now {band}",
                                f"It moved from {a.last_value} to {band}. Open the stock to see which checks changed.")
                    a.last_value, a.triggered_at = band or a.last_value, _now()
            except Exception:
                continue  # one bad symbol must not stop the others
        db.commit()
    finally:
        db.close()


def start_alert_checker(every_seconds: int = 60):
    def loop():
        while True:
            try:
                check_alerts_once()
            except Exception:
                pass
            time.sleep(every_seconds)
    threading.Thread(target=loop, daemon=True, name="alert-checker").start()


# ==================== weekly report card ====================
@router.get("/report/weekly")
def weekly_report(user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Each watchlist stock's last 5 trading sessions vs Nifty 50, plus the equal-weighted watchlist."""
    items = db.scalars(select(WatchlistItem).where(WatchlistItem.user_id == user.id)).all()
    if not items:
        return {"stocks": [], "watchlist_pct": None}
    nifty = market.daily_history("^NSEI", "2y")["Close"]
    n_pct = float(nifty.iloc[-1] / nifty.iloc[-6] - 1) * 100
    rows = []
    for w in items:
        try:
            c = market.daily_history(market.yahoo_symbol(w.symbol, w.exchange), "2y")["Close"]
        except LookupError:
            continue
        rows.append({"symbol": w.symbol, "exchange": w.exchange, "name": universe.name_for(w.symbol),
                     "week_pct": round(float(c.iloc[-1] / c.iloc[-6] - 1) * 100, 2)})
    rows.sort(key=lambda r: -r["week_pct"])
    avg = sum(r["week_pct"] for r in rows) / len(rows) if rows else None
    return {"from": nifty.index[-6].strftime("%Y-%m-%d"), "to": nifty.index[-1].strftime("%Y-%m-%d"),
            "watchlist_pct": round(avg, 2) if avg is not None else None, "nifty_pct": round(n_pct, 2),
            "beat_nifty": sum(r["week_pct"] > n_pct for r in rows), "stocks": rows}


# ==================== paper (practice) portfolio ====================
class TradeIn(BaseModel):
    symbol: str
    exchange: str = "NSE"
    side: str = Field(pattern="^(buy|sell)$")
    qty: int = Field(gt=0, le=100_000)


def _account(user: User, db: Session) -> PaperAccount:
    acc = db.get(PaperAccount, user.id)
    if acc is None:
        acc = PaperAccount(user_id=user.id, cash=START_CASH)
        db.add(acc)
        db.commit()
    return acc


def _positions(user: User, db: Session):
    """Holdings from the trade history using average cost; realised P&L from sells."""
    pos, realised = {}, 0.0
    for t in db.scalars(select(PaperTrade).where(PaperTrade.user_id == user.id).order_by(PaperTrade.at)):
        p = pos.setdefault((t.symbol, t.exchange), {"qty": 0, "cost": 0.0})
        if t.side == "buy":
            p["qty"] += t.qty
            p["cost"] += t.qty * t.price
        else:
            avg = p["cost"] / p["qty"]
            realised += (t.price - avg) * t.qty
            p["cost"] -= avg * t.qty
            p["qty"] -= t.qty
    return {k: v for k, v in pos.items() if v["qty"] > 0}, realised


@router.get("/paper")
def paper(user: User = Depends(current_user), db: Session = Depends(get_db)):
    acc = _account(user, db)
    pos, realised = _positions(user, db)
    holdings, value, invested = [], 0.0, 0.0
    for (sym, ex), p in pos.items():
        try:
            ltp = market.quote(market.yahoo_symbol(sym, ex))["price"]
        except LookupError:
            ltp = p["cost"] / p["qty"]
        cur = ltp * p["qty"]
        value += cur
        invested += p["cost"]
        holdings.append({"symbol": sym, "exchange": ex, "name": universe.name_for(sym), "qty": p["qty"],
                         "avg": round(p["cost"] / p["qty"], 2), "ltp": ltp, "value": round(cur, 2),
                         "pnl": round(cur - p["cost"], 2), "pnl_pct": round((cur / p["cost"] - 1) * 100, 2)})
    holdings.sort(key=lambda h: -h["value"])
    trades = db.scalars(select(PaperTrade).where(PaperTrade.user_id == user.id)
                        .order_by(PaperTrade.at.desc()).limit(20)).all()
    total = acc.cash + value
    return {"start_cash": START_CASH, "cash": round(acc.cash, 2), "invested": round(invested, 2),
            "value": round(value, 2), "total": round(total, 2), "total_pnl": round(total - START_CASH, 2),
            "total_pnl_pct": round((total / START_CASH - 1) * 100, 2), "unrealised": round(value - invested, 2),
            "realised": round(realised, 2), "holdings": holdings,
            "trades": [{"symbol": t.symbol, "side": t.side, "qty": t.qty, "price": t.price,
                        "at": t.at.isoformat() + "Z"} for t in trades]}


@router.post("/paper/trade")
def paper_trade(body: TradeIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    t = _ticker(body.symbol, body.exchange)
    try:
        price = market.quote(t)["price"]
    except LookupError as e:
        raise HTTPException(404, str(e))
    acc = _account(user, db)
    sym = body.symbol.upper()
    if body.side == "buy":
        cost = price * body.qty
        if cost > acc.cash + 1e-6:
            raise HTTPException(400, f"Not enough virtual cash: this needs ₹{cost:,.2f}, you have ₹{acc.cash:,.2f}")
        acc.cash -= cost
    else:
        held = _positions(user, db)[0].get((sym, body.exchange), {"qty": 0})["qty"]
        if body.qty > held:
            raise HTTPException(400, f"You hold {held} share{'s' if held != 1 else ''} of {sym}")
        acc.cash += price * body.qty
    db.add(PaperTrade(user_id=user.id, symbol=sym, exchange=body.exchange, side=body.side, qty=body.qty, price=price))
    db.commit()
    return {"ok": True, "price": price, "cash": round(acc.cash, 2)}


@router.post("/paper/reset")
def paper_reset(user: User = Depends(current_user), db: Session = Depends(get_db)):
    db.execute(delete(PaperTrade).where(PaperTrade.user_id == user.id))
    _account(user, db).cash = START_CASH
    db.commit()
    return {"ok": True}
