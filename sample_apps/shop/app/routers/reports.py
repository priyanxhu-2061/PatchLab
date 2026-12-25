from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse

from app.auth import require_user
from app.data import ORDERS

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/summary", dependencies=[Depends(require_user)])
def report_summary():
    order_count = len(ORDERS)
    revenue = sum(map(_order_total, ORDERS))
    return {"orders": order_count, "revenue": revenue}


@router.get("/export", dependencies=[Depends(require_user)], response_class=PlainTextResponse)
def export_report():
    lines = ["id,item,total"]
    for order in ORDERS:
        row = f"{order['id']},{order['item']},{order['total']}"
        lines.append(row)
    return "\n".join(lines)


@router.get("/top-items", dependencies=[Depends(require_user)])
def top_items(limit: int = 2):
    ranked = sorted(ORDERS, key=_order_total, reverse=True)
    best = ranked[:limit]
    return best


def _order_total(order: dict) -> int:
    total = order["total"]
    return total
