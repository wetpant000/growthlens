"""Login and sign-up: bcrypt password hashing and JWT tokens.

Flow: the user signs up or logs in -> the server returns a signed token ->
the app sends it back in the "Authorization: Bearer <token>" header on every request
that needs a logged-in user (for example the watchlist).
"""
import os
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .db import BASE_DIR, User, get_db

TOKEN_DAYS = 7
_SECRET_FILE = os.path.join(BASE_DIR, ".jwt_secret")


def _load_secret():
    """Secret used to sign tokens. Taken from the environment, else created once and kept
    in a local file so logins survive a server restart. Never commit this file."""
    if os.environ.get("GROWTHLENS_SECRET"):
        return os.environ["GROWTHLENS_SECRET"]
    if not os.path.exists(_SECRET_FILE):
        with open(_SECRET_FILE, "w") as f:
            f.write(secrets.token_hex(32))
        os.chmod(_SECRET_FILE, 0o600)
    with open(_SECRET_FILE) as f:
        return f.read().strip()


SECRET = _load_secret()
bearer = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    # bcrypt adds a random salt and is deliberately slow, so stolen hashes are hard to crack
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode(), hashed.encode())


def create_token(user_id: int) -> str:
    exp = datetime.now(timezone.utc) + timedelta(days=TOKEN_DAYS)
    return jwt.encode({"sub": str(user_id), "exp": exp}, SECRET, algorithm="HS256")


def current_user(creds: HTTPAuthorizationCredentials | None = Depends(bearer),
                 db: Session = Depends(get_db)) -> User:
    """FastAPI dependency that rejects the request unless a valid token is sent."""
    if creds is None:
        raise HTTPException(401, "Please log in")
    try:
        user_id = int(jwt.decode(creds.credentials, SECRET, algorithms=["HS256"])["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(401, "Session expired, please log in again")
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(401, "Account not found")
    return user
