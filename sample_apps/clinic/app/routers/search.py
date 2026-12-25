from fastapi import APIRouter, Depends, HTTPException

from app.auth import current_staff
from app.database import db

router = APIRouter(tags=["search"])


@router.get("/supplies/find")
def find_supply(name: str, staff: dict = Depends(current_staff)):
    supply = db.execute(
        """
        SELECT id, name FROM supplies
        WHERE doctor = ? AND name = ?
        """,
        (staff["name"], name),
    ).fetchone()
    if supply is None:
        raise HTTPException(status_code=404, detail="No such supply")
    return dict(supply)


@router.get("/devices/find")
def find_device(name: str, staff: dict = Depends(current_staff)):
    device = db.execute(
        """
        SELECT id, name FROM devices
        WHERE doctor = ? AND name = ?
        """,
        (staff["name"], name),
    ).fetchone()
    if device is None:
        raise HTTPException(status_code=404, detail="No such device")
    return dict(device)


@router.get("/contacts/find")
def find_contact(name: str, staff: dict = Depends(current_staff)):
    contact = db.execute(
        """
        SELECT id, name FROM contacts
        WHERE doctor = ? AND name = ?
        """,
        (staff["name"], name),
    ).fetchone()
    if contact is None:
        raise HTTPException(status_code=404, detail="No such contact")
    return dict(contact)
