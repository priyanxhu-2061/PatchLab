from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from app.database import db
from app.security import get_account

router = APIRouter(tags=["search"])


@router.get("/clubs/find")
def find_club(name: str, account: Annotated[dict, Depends(get_account)]):
    club = db.execute(
        "SELECT id, name FROM clubs WHERE name = ? AND student_id = ?",
        (name, account["student_id"]),
    ).fetchone()
    if club is None:
        raise HTTPException(404, "No such club")
    return dict(club)


@router.get("/books/find")
def find_book(name: str, account: Annotated[dict, Depends(get_account)]):
    book = db.execute(
        "SELECT id, name FROM books WHERE name = ? AND student_id = ?",
        (name, account["student_id"]),
    ).fetchone()
    if book is None:
        raise HTTPException(404, "No such book")
    return dict(book)


@router.get("/trips/find")
def find_trip(name: str, account: Annotated[dict, Depends(get_account)]):
    trip = db.execute(
        "SELECT id, name FROM trips WHERE name = ? AND student_id = ?",
        (name, account["student_id"]),
    ).fetchone()
    if trip is None:
        raise HTTPException(404, "No such trip")
    return dict(trip)
