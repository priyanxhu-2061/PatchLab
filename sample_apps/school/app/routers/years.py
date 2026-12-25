import logging
import sqlite3
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.database import db
from app.partner import ask_partner
from app.security import get_account

router = APIRouter(tags=["years"])
logger = logging.getLogger(__name__)

THIS_YEAR = 2026
OLD_FILES = "/srv/school-data/certificates"


@router.get("/certificates/{year}")
def get_certificate(year: int, account: Annotated[dict, Depends(get_account)]):
    if year == THIS_YEAR:
        return {"year": year, "for": account["student_id"]}
    try:
        with open(f"{OLD_FILES}/{year}.txt", encoding="utf-8") as file:
            text = file.read()
    except OSError as error:
        logger.warning("Certificate failed: %s", error)
        raise HTTPException(503, "Certificates are not available right now")
    return {"year": year, "for": account["student_id"], "text": text}


@router.get("/exams/{year}")
def list_exams(year: int, account: Annotated[dict, Depends(get_account)]):
    query = "SELECT id, name FROM exams WHERE student_id = ?"
    if year != THIS_YEAR:
        query = "SELECT id, name FROM exams_archive WHERE student_id = ?"
    try:
        rows = db.execute(query, (account["student_id"],)).fetchall()
    except sqlite3.Error as error:
        logger.warning("Exams failed: %s", error)
        raise HTTPException(503, "Exam lists are not available right now")
    return [dict(row) for row in rows]


@router.get("/buses/{year}")
def get_bus(year: int, account: Annotated[dict, Depends(get_account)]):
    try:
        status = ask_partner(year)
    except ConnectionError as error:
        logger.warning("Bus failed: %s", error)
        raise HTTPException(503, "Bus times are not available right now")
    return {"for": account["student_id"], "status": status}
