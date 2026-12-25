from typing import Annotated

from fastapi import APIRouter, Depends

from app.data import NOTICES, STAFF
from app.security import require_teacher

router = APIRouter(tags=["staff"])


@router.get("/staff/contacts")
def staff_contacts(teacher: Annotated[dict, Depends(require_teacher)]):
    contacts = {}
    for member in STAFF:
        contacts[member["name"]] = member["phone"]
    return contacts


@router.get("/notices")
def list_notices():
    latest = list(NOTICES)
    return latest
