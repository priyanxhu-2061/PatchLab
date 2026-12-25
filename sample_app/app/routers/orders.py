from fastapi import APIRouter, Depends

from app.auth import require_user
from app.data import ORDERS

router = APIRouter(prefix="/orders", tags=["orders"])


@router.get("")
def list_orders(user: dict = Depends(require_user)):
    own_orders = []
    for order in ORDERS:
        if order["owner"] == user["name"]:
            own_orders.append(order)
    return own_orders
