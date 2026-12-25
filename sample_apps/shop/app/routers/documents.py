import logging
import sqlite3

from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_user
from app.database import db
from app.partner import ask_partner

router = APIRouter(tags=["documents"])
logger = logging.getLogger(__name__)

THIS_YEAR = 2026
OLD_FILES = "/srv/shop-data/receipts"


@router.get("/receipts/{year}")
def get_receipt(year: int, user: dict = Depends(require_user)):
    if year == THIS_YEAR:
        return {"year": year, "for": user["name"]}
    try:
        with open(f"{OLD_FILES}/{year}.txt", encoding="utf-8") as file:
            text = file.read()
    except OSError as error:
        logger.warning("Receipt failed: %s", error)
        raise HTTPException(status_code=503, detail="Receipts are not available right now")
    return {"year": year, "for": user["name"], "text": text}


@router.get("/returns/{year}")
def list_returns(year: int, user: dict = Depends(require_user)):
    query = "SELECT id, name FROM returns WHERE owner = ?"
    if year != THIS_YEAR:
        query = "SELECT id, name FROM returns_archive WHERE owner = ?"
    try:
        rows = db.execute(query, (user["name"],)).fetchall()
    except sqlite3.Error as error:
        logger.warning("Returns failed: %s", error)
        raise HTTPException(status_code=503, detail="Returns are not available right now")
    return [dict(row) for row in rows]


@router.get("/deliveries/{year}")
def get_delivery(year: int, user: dict = Depends(require_user)):
    try:
        status = ask_partner(year)
    except ConnectionError as error:
        logger.warning("Delivery failed: %s", error)
        raise HTTPException(status_code=503, detail="Delivery dates are not available right now")
    return {"for": user["name"], "status": status}
