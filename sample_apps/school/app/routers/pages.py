from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.data import ACCOUNTS, CLUB_REQUESTS, HOMEWORKS
from app.security import get_account

router = APIRouter(tags=["pages"])


def own_page(pages: dict, name: str) -> dict:
    if name not in pages:
        raise HTTPException(status_code=404, detail="You have no such page")
    return pages[name]


class AccountPage(BaseModel):
    """Staff tools use this model too."""

    nickname: str | None = None
    hobby: str | None = None
    role: str | None = None
    fee_discount: int | None = None


@router.get("/account")
def read_account(account: Annotated[dict, Depends(get_account)]):
    return own_page(ACCOUNTS, account["name"])


@router.patch("/account")
def update_account(changes: AccountPage, account: Annotated[dict, Depends(get_account)]):
    page = own_page(ACCOUNTS, account["name"])
    values = changes.model_dump(include={"nickname", "hobby"}, exclude_unset=True)
    page.update(values)
    return {"saved": sorted(values)}


class Homework(BaseModel):
    """Staff tools use this model too."""

    title: str | None = None
    answer: str | None = None
    score: int | None = None
    marked_by: str | None = None


@router.get("/homework")
def read_homework(account: Annotated[dict, Depends(get_account)]):
    return own_page(HOMEWORKS, account["name"])


@router.patch("/homework")
def update_homework(changes: Homework, account: Annotated[dict, Depends(get_account)]):
    page = own_page(HOMEWORKS, account["name"])
    values = changes.model_dump(include={"title", "answer"}, exclude_unset=True)
    page.update(values)
    return {"saved": sorted(values)}


class ClubRequest(BaseModel):
    """Staff tools use this model too."""

    club: str | None = None
    reason: str | None = None
    approved: bool | None = None
    leader: bool | None = None


@router.get("/club-request")
def read_club_request(account: Annotated[dict, Depends(get_account)]):
    return own_page(CLUB_REQUESTS, account["name"])


@router.patch("/club-request")
def update_club_request(changes: ClubRequest, account: Annotated[dict, Depends(get_account)]):
    page = own_page(CLUB_REQUESTS, account["name"])
    values = changes.model_dump(include={"club", "reason"}, exclude_unset=True)
    page.update(values)
    return {"saved": sorted(values)}
