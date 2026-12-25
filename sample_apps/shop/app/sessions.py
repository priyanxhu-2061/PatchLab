"""Signed logins that end after a while. The key is for this sample app only."""

import base64
import hashlib
import hmac
import json
import time

from fastapi import Header, HTTPException

KEY = b"demo-key-for-the-sample-shop-app"


def sign(text: str) -> str:
    return hmac.new(KEY, text.encode(), hashlib.sha256).hexdigest()


def make_token(name: str, kind: str, seconds: int) -> str:
    data = {"name": name, "kind": kind, "expires": time.time() + seconds}
    text = base64.urlsafe_b64encode(json.dumps(data).encode()).decode()
    return f"{text}.{sign(text)}"


def read_token(token: str, kind: str) -> dict | None:
    """The data in a token that this app has signed, or None."""
    text, _, signature = token.partition(".")
    if not hmac.compare_digest(signature.encode(), sign(text).encode()):
        return None
    data = json.loads(base64.urlsafe_b64decode(text))
    return data if data["kind"] == kind else None


def browser_user(x_session: str = Header(default="")) -> dict:
    session = read_token(x_session, "browser")
    if session is None:
        raise HTTPException(status_code=401, detail="Please log in")
    if session["expires"] <= time.time():
        raise HTTPException(status_code=401, detail="Please log in again")
    return session


def phone_user(x_phone_token: str = Header(default="")) -> dict:
    session = read_token(x_phone_token, "phone")
    if session is None:
        raise HTTPException(status_code=401, detail="Please log in")
    if session["expires"] <= time.time():
        raise HTTPException(status_code=401, detail="Please log in again")
    return session


def courier_user(x_courier_token: str = Header(default="")) -> dict:
    session = read_token(x_courier_token, "courier")
    if session is None:
        raise HTTPException(status_code=401, detail="Please log in")
    if session["expires"] <= time.time():
        raise HTTPException(status_code=401, detail="Please log in again")
    return session
