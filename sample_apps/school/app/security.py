from typing import Annotated

from fastapi import Depends, Header, HTTPException

from app.data import TOKENS


def get_account(x_token: Annotated[str, Header()] = "") -> dict:
    account = TOKENS.get(x_token)
    if account is None:
        raise HTTPException(401, "Please log in")
    return account


def require_teacher(account: Annotated[dict, Depends(get_account)]) -> dict:
    if account["role"] != "teacher":
        raise HTTPException(403, "Teachers only")
    return account
