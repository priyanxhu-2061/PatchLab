from fastapi import APIRouter, Depends

from app.auth import require_admin
from app.data import AUDIT_LOG

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/audit-log", dependencies=[Depends(require_admin)])
def read_audit_log():
    entries = list(reversed(AUDIT_LOG))
    count = len(entries)
    return {"count": count, "entries": entries}
