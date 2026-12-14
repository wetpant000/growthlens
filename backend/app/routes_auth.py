"""Passwordless sign-in: "Sign in with Google" and one-time email codes.

Google: the website shows Google's button; Google gives it a signed ID token; we verify the token's
signature and audience with Google's public keys and read the verified email. Needs GOOGLE_CLIENT_ID.

Email code: we email a 6-digit code (hashed in the database, valid 10 minutes, 5 attempts).
Needs SMTP_HOST, SMTP_PORT, SMTP_USER, SMTP_PASSWORD (for Gmail: an app password) and optionally SMTP_FROM.
Without SMTP settings the code is printed to the server console instead: for local testing only.
"""
import os
import secrets
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage

import bcrypt
import requests
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .auth import create_token
from .db import LoginCode, User, get_db

router = APIRouter(prefix="/api/auth")
NO_PASSWORD = "!"  # marks accounts that sign in with Google or email codes; never matches a bcrypt hash
CODE_MINUTES, MAX_ATTEMPTS, RESEND_SECONDS = 10, 5, 60


def _now():
    return datetime.now(timezone.utc).replace(tzinfo=None)  # SQLite stores naive UTC


def _user_for(email: str, db: Session) -> User:
    """Find the account for this verified email, or create a passwordless one."""
    email = email.lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, password_hash=NO_PASSWORD)
        db.add(user)
        db.commit()
    return user


@router.get("/config")
def config():
    """Tells the website which sign-in options are switched on."""
    return {"google_client_id": os.environ.get("GOOGLE_CLIENT_ID"),
            "email_code": _email_sender() is not None or _dev_codes(), "email_code_dev_mode": _email_sender() is None}


def _email_sender():
    """How login codes are emailed: Brevo's web API (works on hosts that block SMTP, like Render's free plan) or SMTP."""
    if os.environ.get("BREVO_API_KEY") and os.environ.get("EMAIL_FROM"):
        return "brevo"
    if os.environ.get("SMTP_HOST"):
        return "smtp"
    return None


def _dev_codes():
    # Without an email service, codes are printed in the console: fine on your own computer, never on a deployed server.
    return not os.environ.get("RENDER")


# ---------- Sign in with Google ----------
class GoogleToken(BaseModel):
    credential: str = Field(max_length=4096)


@router.post("/google")
def google_sign_in(body: GoogleToken, db: Session = Depends(get_db)):
    client_id = os.environ.get("GOOGLE_CLIENT_ID")
    if not client_id:
        raise HTTPException(503, "Google sign-in is not set up on this server")
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token
    try:
        info = id_token.verify_oauth2_token(body.credential, google_requests.Request(), client_id)
    except ValueError:
        raise HTTPException(401, "Google sign-in failed, please try again")
    if not info.get("email") or not info.get("email_verified"):
        raise HTTPException(401, "Your Google account email is not verified")
    user = _user_for(info["email"], db)
    return {"token": create_token(user.id), "email": user.email}


# ---------- One-time email code ----------
class CodeRequest(BaseModel):
    email: EmailStr


class CodeVerify(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


def _send_code(email: str, code: str):
    subject = f"Your GrowthLens login code: {code}"
    text = (f"Your GrowthLens login code is {code}.\n\nIt expires in {CODE_MINUTES} minutes. "
            "If you didn't ask for it, you can ignore this email.")
    sender = _email_sender()
    if sender is None:
        print(f"[DEV ONLY] Login code for {email}: {code}  (set BREVO_API_KEY or SMTP_* to send real emails)", flush=True)
        return
    if sender == "brevo":
        r = requests.post("https://api.brevo.com/v3/smtp/email", timeout=15,
                          headers={"api-key": os.environ["BREVO_API_KEY"], "accept": "application/json"},
                          json={"sender": {"name": "GrowthLens", "email": os.environ["EMAIL_FROM"]},
                                "to": [{"email": email}], "subject": subject, "textContent": text})
        r.raise_for_status()
        return
    host = os.environ["SMTP_HOST"]
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = os.environ.get("SMTP_FROM", os.environ["SMTP_USER"])
    msg["To"] = email
    msg.set_content(text)
    with smtplib.SMTP(host, int(os.environ.get("SMTP_PORT", 587)), timeout=15) as s:
        s.starttls()
        s.login(os.environ["SMTP_USER"], os.environ["SMTP_PASSWORD"])
        s.send_message(msg)


@router.post("/code/request")
def request_code(body: CodeRequest, db: Session = Depends(get_db)):
    if _email_sender() is None and not _dev_codes():
        raise HTTPException(503, "Email codes are not set up on this server. Use a password instead.")
    email = body.email.lower()
    last = db.scalar(select(LoginCode).where(LoginCode.email == email).order_by(LoginCode.created_at.desc()))
    if last and (_now() - last.created_at).total_seconds() < RESEND_SECONDS:
        raise HTTPException(429, "Please wait a minute before asking for another code")
    code = f"{secrets.randbelow(1_000_000):06d}"
    db.add(LoginCode(email=email, code_hash=bcrypt.hashpw(code.encode(), bcrypt.gensalt()).decode(),
                     expires_at=_now() + timedelta(minutes=CODE_MINUTES)))
    db.commit()
    try:
        _send_code(email, code)
    except Exception:
        raise HTTPException(502, "Couldn't send the email. Please try again later.")
    return {"ok": True, "expires_minutes": CODE_MINUTES}


@router.post("/code/verify")
def verify_code(body: CodeVerify, db: Session = Depends(get_db)):
    email = body.email.lower()
    row = db.scalar(select(LoginCode).where(LoginCode.email == email, LoginCode.used.is_(False))
                    .order_by(LoginCode.created_at.desc()))
    if row is None or row.expires_at < _now() or row.attempts >= MAX_ATTEMPTS:
        raise HTTPException(401, "This code has expired. Ask for a new one.")
    row.attempts += 1
    if not bcrypt.checkpw(body.code.encode(), row.code_hash.encode()):
        db.commit()
        left = MAX_ATTEMPTS - row.attempts
        raise HTTPException(401, f"Wrong code. {left} attempt{'s' if left != 1 else ''} left." if left else
                            "Too many wrong attempts. Ask for a new code.")
    row.used = True
    db.commit()
    user = _user_for(email, db)
    return {"token": create_token(user.id), "email": user.email}
