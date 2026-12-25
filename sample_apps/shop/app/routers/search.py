from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_user
from app.database import db

router = APIRouter(tags=["search"])


@router.get("/wishlist/find")
def find_wish(name: str, user: dict = Depends(require_user)):
    query = db.execute(
        "SELECT id, name FROM wishes WHERE owner = ? AND name = ?", (user["name"], name)
    )
    wish = query.fetchone()
    if wish is None:
        raise HTTPException(status_code=404, detail="No such wish")
    return dict(wish)


@router.get("/gift-cards/find")
def find_gift_card(name: str, user: dict = Depends(require_user)):
    query = db.execute(
        "SELECT id, name FROM gift_cards WHERE owner = ? AND name = ?", (user["name"], name)
    )
    gift_card = query.fetchone()
    if gift_card is None:
        raise HTTPException(status_code=404, detail="No such gift card")
    return dict(gift_card)


@router.get("/reviews/find")
def find_review(name: str, user: dict = Depends(require_user)):
    query = db.execute(
        "SELECT id, name FROM reviews WHERE owner = ? AND name = ?", (user["name"], name)
    )
    review = query.fetchone()
    if review is None:
        raise HTTPException(status_code=404, detail="No such review")
    return dict(review)
