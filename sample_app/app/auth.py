from fastapi import Depends, Header, HTTPException

from app.data import TOKENS


def require_user(authorization: str = Header(default="")) -> dict:
    scheme, _, token = authorization.partition(" ")
    account = TOKENS.get(token)
    if scheme.lower() != "bearer" or account is None:
        raise HTTPException(status_code=401, detail="Please log in")
    return account


def require_admin(user: dict = Depends(require_user)) -> dict:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="Admins only")
    return user
