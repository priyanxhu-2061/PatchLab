from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.data import TOKENS

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="token")


def current_staff(token: str = Depends(oauth2_scheme)) -> dict:
    member = TOKENS.get(token)
    if member is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown token")
    return member
