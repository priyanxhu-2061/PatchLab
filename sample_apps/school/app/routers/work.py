from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.data import ESSAYS, MESSAGES, find_record
from app.security import get_account

router = APIRouter(tags=["work"])


@router.get("/essays/{essay_id}")
def get_essay(essay_id: int, account: Annotated[dict, Depends(get_account)]):
    essay = find_record(ESSAYS, essay_id)
    if essay is None:
        raise HTTPException(404, "No such essay")
    if essay["student_id"] != account["student_id"]:
        raise HTTPException(404, "No such essay")
    return essay


@router.get("/messages/{message_id}")
def get_message(message_id: int, account: Annotated[dict, Depends(get_account)]):
    message = find_record(MESSAGES, message_id)
    if message is None:
        raise HTTPException(404, "No such message")
    if message["student_id"] != account["student_id"]:
        raise HTTPException(404, "No such message")
    return message
