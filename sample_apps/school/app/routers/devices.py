from typing import Annotated

from fastapi import APIRouter, Depends

from app.sessions import exam_user, parent_user, web_user

router = APIRouter(tags=["devices"])


@router.get("/web/news")
def web_news(session: Annotated[dict, Depends(web_user)]):
    return {"for": session["name"], "news": "Sports day is on Friday"}


@router.get("/parents/letter")
def parent_letter(session: Annotated[dict, Depends(parent_user)]):
    return {"for": session["name"], "letter": "The trip needs a signed form"}


@router.get("/exam-room/rules")
def exam_rules(session: Annotated[dict, Depends(exam_user)]):
    return {"for": session["name"], "rules": ["No phones", "Write clearly"]}
