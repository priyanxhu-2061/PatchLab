from typing import Annotated

from fastapi import APIRouter, Depends

from app.data import ATTENDANCE, STUDENTS
from app.security import require_teacher

router = APIRouter(prefix="/students", tags=["students"])


@router.get("")
def list_students(teacher: Annotated[dict, Depends(require_teacher)], year: int | None = None):
    selected = []
    for student in STUDENTS:
        if year is None or student["year"] == year:
            selected.append(student)
    return selected


@router.get("/attendance")
def attendance_report(teacher: Annotated[dict, Depends(require_teacher)]):
    present = 0
    for entry in ATTENDANCE:
        if entry["present"]:
            present += 1
    total = len(ATTENDANCE)
    return {"present": present, "absent": total - present}
