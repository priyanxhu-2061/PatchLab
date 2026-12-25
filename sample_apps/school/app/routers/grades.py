from typing import Annotated

from fastapi import APIRouter, Depends

from app.data import GRADES
from app.security import require_teacher

router = APIRouter(prefix="/grades", tags=["grades"])


@router.get("/summary")
def grade_summary(teacher: Annotated[dict, Depends(require_teacher)]):
    scores = {}
    for grade in GRADES:
        subject = grade["subject"]
        scores.setdefault(subject, []).append(grade["score"])
    averages = {}
    for subject, values in scores.items():
        averages[subject] = sum(values) / len(values)
    return averages


@router.get("/my-subject")
def my_subject_grades(teacher: Annotated[dict, Depends(require_teacher)]):
    own = []
    for grade in GRADES:
        if grade["subject"] == teacher["subject"]:
            own.append(grade)
    return own
