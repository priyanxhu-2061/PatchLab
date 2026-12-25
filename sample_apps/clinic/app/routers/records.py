from fastapi import APIRouter, Depends, HTTPException

from app.auth import current_staff
from app.data import NOTES, REFERRALS, find_record

router = APIRouter(tags=["records"])


@router.get("/notes/{note_id}")
def get_note(note_id: int, staff: dict = Depends(current_staff)):
    note = find_record(NOTES, note_id)
    if note is None or note["doctor"] != staff["name"]:
        raise HTTPException(status_code=404, detail="No such note")
    return note


@router.get("/referrals/{referral_id}")
def get_referral(referral_id: int, staff: dict = Depends(current_staff)):
    referral = find_record(REFERRALS, referral_id)
    if referral is None or referral["doctor"] != staff["name"]:
        raise HTTPException(status_code=404, detail="No such referral")
    return referral
