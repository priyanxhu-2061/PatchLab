from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.auth import current_staff
from app.data import ROOM_BOOKINGS, SHIFT_REQUESTS, STAFF_PROFILES

router = APIRouter(tags=["pages"])


def own_page(pages: dict, name: str) -> dict:
    if name not in pages:
        raise HTTPException(status_code=404, detail="You have no such page")
    return pages[name]


class StaffProfile(BaseModel):
    """Staff tools use this model too."""

    phone: str | None = None
    languages: str | None = None
    role: str | None = None
    licence_checked: bool | None = None


@router.get("/staff-profile")
def read_staff_profile(staff: dict = Depends(current_staff)):
    return own_page(STAFF_PROFILES, staff["name"])


@router.patch("/staff-profile")
def update_staff_profile(changes: StaffProfile, staff: dict = Depends(current_staff)):
    page = own_page(STAFF_PROFILES, staff["name"])
    values = changes.model_dump(include={"phone", "languages"}, exclude_unset=True)
    page.update(values)
    return {"saved": sorted(values)}


class ShiftRequest(BaseModel):
    """Staff tools use this model too."""

    day: str | None = None
    reason: str | None = None
    approved: bool | None = None
    extra_pay: int | None = None


@router.get("/shift-request")
def read_shift_request(staff: dict = Depends(current_staff)):
    return own_page(SHIFT_REQUESTS, staff["name"])


@router.patch("/shift-request")
def update_shift_request(changes: ShiftRequest, staff: dict = Depends(current_staff)):
    page = own_page(SHIFT_REQUESTS, staff["name"])
    values = changes.model_dump(include={"day", "reason"}, exclude_unset=True)
    page.update(values)
    return {"saved": sorted(values)}


class RoomBooking(BaseModel):
    """Staff tools use this model too."""

    room: str | None = None
    purpose: str | None = None
    confirmed: bool | None = None
    priority: int | None = None


@router.get("/room-booking")
def read_room_booking(staff: dict = Depends(current_staff)):
    return own_page(ROOM_BOOKINGS, staff["name"])


@router.patch("/room-booking")
def update_room_booking(changes: RoomBooking, staff: dict = Depends(current_staff)):
    page = own_page(ROOM_BOOKINGS, staff["name"])
    values = changes.model_dump(include={"room", "purpose"}, exclude_unset=True)
    page.update(values)
    return {"saved": sorted(values)}
