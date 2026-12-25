from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.data import GRADES, find_record
from app.security import get_account, require_teacher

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


@router.get("/{grade_id}")
def get_grade(grade_id: int, account: Annotated[dict, Depends(get_account)]):
    grade = find_record(GRADES, grade_id)
    if grade is None:
        raise HTTPException(404, "No such grade")
    if grade["student_id"] != account["student_id"]:
        raise HTTPException(404, "No such grade")
    return grade
