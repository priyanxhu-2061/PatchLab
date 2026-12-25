from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import require_user
from app.data import PROFILES, SELLER_PAGES, SUBSCRIPTIONS

router = APIRouter(tags=["pages"])


def own_page(pages: dict, name: str) -> dict:
    if name not in pages:
        raise HTTPException(status_code=404, detail="You have no such page")
    return pages[name]


class Profile(BaseModel):
    """Staff tools use this model too."""

    city: str | None = None
    phone: str | None = None
    role: str | None = None
    credit: int | None = None


@router.get("/profile")
def read_profile(user: dict = Depends(require_user)):
    return own_page(PROFILES, user["name"])


@router.patch("/profile")
def update_profile(changes: Profile, user: dict = Depends(require_user)):
    page = own_page(PROFILES, user["name"])
    values = changes.model_dump(include={"city", "phone"}, exclude_unset=True)
    page.update(values)
    return {"saved": sorted(values)}


class Subscription(BaseModel):
    """Staff tools use this model too."""

    box_size: str | None = None
    note: str | None = None
    price: int | None = None
    free_months: int | None = None


@router.get("/subscription")
def read_subscription(user: dict = Depends(require_user)):
    return own_page(SUBSCRIPTIONS, user["name"])


@router.patch("/subscription")
def update_subscription(changes: Subscription, user: dict = Depends(require_user)):
    page = own_page(SUBSCRIPTIONS, user["name"])
    values = changes.model_dump(include={"box_size", "note"}, exclude_unset=True)
    page.update(values)
    return {"saved": sorted(values)}


class SellerPage(BaseModel):
    """Staff tools use this model too."""

    headline: str | None = None
    about: str | None = None
    verified: bool | None = None
    commission: int | None = None


@router.get("/seller-page")
def read_seller_page(user: dict = Depends(require_user)):
    return own_page(SELLER_PAGES, user["name"])


@router.patch("/seller-page")
def update_seller_page(changes: SellerPage, user: dict = Depends(require_user)):
    page = own_page(SELLER_PAGES, user["name"])
    values = changes.model_dump(include={"headline", "about"}, exclude_unset=True)
    page.update(values)
    return {"saved": sorted(values)}
