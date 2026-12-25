from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_user
from app.data import ORDERS, find_record

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("")
def list_orders(user: dict = Depends(require_user)):
    own_orders = []
    for order in ORDERS:
        if order["owner"] == user["name"]:
            own_orders.append(order)
    return own_orders


@router.get("/{order_id}")
def get_order(order_id: int, user: dict = Depends(require_user)):
    order = find_record(ORDERS, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="No such order")
    if order["owner"] != user["name"]:
        raise HTTPException(status_code=404, detail="No such order")
    return order


@router.get("/{order_id}/invoice")
def get_invoice(order_id: int, user: dict = Depends(require_user)):
    order = find_record(ORDERS, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="No such order")
    if order["owner"] != user["name"]:
        raise HTTPException(status_code=404, detail="No such order")
    tax = order["total"] * 13 // 100
    return {"order": order["id"], "tax": tax, "total": order["total"] + tax}
