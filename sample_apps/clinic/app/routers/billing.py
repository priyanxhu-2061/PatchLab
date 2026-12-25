from fastapi import APIRouter, Depends

from app.auth import current_staff
from app.data import INVOICES

router = APIRouter(prefix="/billing", tags=["billing"])


@router.get("/report")
def billing_report(staff: dict = Depends(current_staff)):
    billed = 0
    unpaid = 0
    for invoice in INVOICES:
        amount = invoice["amount"]
        billed += amount
        if not invoice["paid"]:
            unpaid += amount
    return {"billed": billed, "unpaid": unpaid}
