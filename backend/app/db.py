"""Database setup: users and their watchlists, stored in a local SQLite file.

SQLite is a single file, perfect while developing. Switching to PostgreSQL later
only means changing DATABASE_URL.
"""
import os
from datetime import datetime, timezone

from sqlalchemy import ForeignKey, String, UniqueConstraint, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATABASE_URL = os.environ.get("DATABASE_URL", f"sqlite:///{os.path.join(BASE_DIR, 'growthlens.db')}")
# Hosted Postgres (e.g. Neon) gives "postgresql://..." URLs; use the installed psycopg 3 driver for them.
DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1).replace("postgresql://", "postgresql+psycopg://", 1)

engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {})
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(100))  # bcrypt hash, never the password itself
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class WatchlistItem(Base):
    __tablename__ = "watchlist"
    __table_args__ = (UniqueConstraint("user_id", "symbol", "exchange"),)  # no duplicates per user
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    exchange: Mapped[str] = mapped_column(String(3))  # "NSE" or "BSE"
    added_at: Mapped[datetime] = mapped_column(default=utcnow)


class Alert(Base):
    """A user's alert on one stock. kind: price_above | price_below | volume_spike | health_change."""
    __tablename__ = "alerts"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    symbol: Mapped[str] = mapped_column(String(32))
    exchange: Mapped[str] = mapped_column(String(3), default="NSE")
    kind: Mapped[str] = mapped_column(String(20))
    threshold: Mapped[float | None] = mapped_column(default=None)  # price level, or volume multiple
    last_value: Mapped[str | None] = mapped_column(String(20), default=None)  # e.g. the last Health band seen
    active: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)
    triggered_at: Mapped[datetime | None] = mapped_column(default=None)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(String(500))
    link: Mapped[str | None] = mapped_column(String(200), default=None)
    read: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class PredictionLog(Base):
    """Every 5-day forecast the app shows, saved when it is made and graded 5 trading days later.
    One row per stock per data date, so refreshing a page never logs the same forecast twice."""
    __tablename__ = "prediction_log"
    __table_args__ = (UniqueConstraint("symbol", "exchange", "as_of"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    exchange: Mapped[str] = mapped_column(String(3))
    as_of: Mapped[str] = mapped_column(String(10))  # date of the last close the forecast used
    direction: Mapped[str] = mapped_column(String(4))  # "up" or "down"
    prob_up: Mapped[float]
    low: Mapped[float]
    high: Mapped[float]
    last_close: Mapped[float]
    model_trained_on: Mapped[str | None] = mapped_column(String(10), default=None)
    logged_at: Mapped[datetime] = mapped_column(default=utcnow)
    outcome_date: Mapped[str | None] = mapped_column(String(10), default=None)
    outcome_close: Mapped[float | None] = mapped_column(default=None)
    hit: Mapped[bool | None] = mapped_column(default=None)  # direction correct?
    in_range: Mapped[bool | None] = mapped_column(default=None)  # inside the 80% range?
    went_up: Mapped[bool | None] = mapped_column(default=None)  # for the "always up" baseline


class LoginCode(Base):
    """One-time email login code. Only a hash of the code is stored."""
    __tablename__ = "login_codes"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    code_hash: Mapped[str] = mapped_column(String(100))
    expires_at: Mapped[datetime]
    attempts: Mapped[int] = mapped_column(default=0)
    used: Mapped[bool] = mapped_column(default=False)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


def init_db():
    Base.metadata.create_all(engine)


def get_db():
    """FastAPI dependency: one database session per request, always closed afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
