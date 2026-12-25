from fastapi import APIRouter, Depends

from app.sessions import desk_user, tablet_user, visiting_user

router = APIRouter(tags=["devices"])


@router.get("/desk/today")
def desk_today(session: dict = Depends(desk_user)):
    return {"for": session["name"], "waiting": 4}


@router.get("/tablet/rounds")
def tablet_rounds(session: dict = Depends(tablet_user)):
    return {"for": session["name"], "rooms": [2, 5]}


@router.get("/visiting/notice")
def visiting_notice(session: dict = Depends(visiting_user)):
    return {"for": session["name"], "notice": "Visits end at 18:00"}
