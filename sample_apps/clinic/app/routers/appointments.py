from fastapi import APIRouter, Depends, HTTPException

from app.auth import current_staff
from app.data import APPOINTMENTS, find_record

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


@router.get("/{appointment_id}")
def get_appointment(appointment_id: int, staff: dict = Depends(current_staff)):
    appointment = find_record(APPOINTMENTS, appointment_id)
    if appointment is None or appointment["doctor"] != staff["name"]:
        raise HTTPException(status_code=404, detail="No such appointment")
    return appointment


def _start_time(appointment: dict) -> str:
    time = appointment["time"]
    return time
