import logging
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from app.auth import current_staff
from app.database import db
from app.partner import ask_partner

router = APIRouter(tags=["history"])
logger = logging.getLogger(__name__)

THIS_YEAR = 2026
OLD_FILES = "/srv/clinic-data/lab-reports"


@router.get("/lab-reports/{year}")
def get_lab_report(year: int, staff: dict = Depends(current_staff)):
    if year == THIS_YEAR:
        return {"year": year, "for": staff["name"]}
    try:
        with open(f"{OLD_FILES}/{year}.txt", encoding="utf-8") as file:
            text = file.read()
    except OSError as error:
        logger.warning("Lab report failed: %s", error)
        raise HTTPException(status_code=503, detail="Lab reports are not available right now")
    return {"year": year, "for": staff["name"], "text": text}


@router.get("/visits/{year}")
def list_visits(year: int, staff: dict = Depends(current_staff)):
    query = "SELECT id, name FROM visits WHERE doctor = ?"
    if year != THIS_YEAR:
        query = "SELECT id, name FROM visits_archive WHERE doctor = ?"
    try:
        rows = db.execute(query, (staff["name"],)).fetchall()
    except sqlite3.Error as error:
        logger.warning("Visits failed: %s", error)
        raise HTTPException(status_code=503, detail="Past visits are not available right now")
    return [dict(row) for row in rows]


@router.get("/insurance/{year}")
def get_insurance(year: int, staff: dict = Depends(current_staff)):
    try:
        status = ask_partner(year)
    except ConnectionError as error:
        logger.warning("Insurance failed: %s", error)
        raise HTTPException(status_code=503, detail="Insurance claims are not available right now")
    return {"for": staff["name"], "status": status}
