from fastapi import APIRouter, Depends

from app.sessions import browser_user, courier_user, phone_user

router = APIRouter(tags=["devices"])


@router.get("/basket")
def basket(session: dict = Depends(browser_user)):
    return {"for": session["name"], "items": ["Mug"]}


@router.get("/phone/home")
def phone_home(session: dict = Depends(phone_user)):
    return {"for": session["name"], "news": "Free delivery this week"}


@router.get("/courier/stops")
def courier_stops(session: dict = Depends(courier_user)):
    return {"for": session["name"], "stops": ["Lakeside", "Old Bazaar"]}
