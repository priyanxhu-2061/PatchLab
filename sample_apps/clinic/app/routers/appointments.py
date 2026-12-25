from fastapi import APIRouter, Depends

from app.auth import current_staff
from app.data import APPOINTMENTS

router = APIRouter(prefix="/appointments", tags=["appointments"])


@router.get("/today")
def todays_appointments(staff: dict = Depends(current_staff)):
    today = []
    for appointment in APPOINTMENTS:
        if appointment["day"] == "today":
            today.append(appointment)
    today.sort(key=_start_time)
    return today


@router.get("/mine")
def my_appointments(staff: dict = Depends(current_staff)):
    own = []
    for appointment in APPOINTMENTS:
        if appointment["doctor"] == staff["name"]:
            own.append(appointment)
    return own


def _start_time(appointment: dict) -> str:
    time = appointment["time"]
    return time
