from fastapi import APIRouter, Depends

from app.auth import current_staff
from app.data import PATIENTS, PRESCRIPTIONS

router = APIRouter(prefix="/patients", tags=["patients"])


@router.get("")
def list_patients(search: str = "", staff: dict = Depends(current_staff)):
    wanted = search.lower()
    matches = []
    for patient in PATIENTS:
        if wanted in patient["name"].lower():
            matches.append(patient)
    return matches


@router.get("/{patient_id}/prescriptions")
def patient_prescriptions(patient_id: int, staff: dict = Depends(current_staff)):
    found = []
    for prescription in PRESCRIPTIONS:
        if prescription["patient_id"] == patient_id:
            found.append(prescription)
    return found
