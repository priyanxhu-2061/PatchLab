from fastapi import APIRouter, Depends, HTTPException

from app.auth import require_user
from app.data import ADDRESSES, find_record

router = APIRouter(prefix="/addresses", tags=["addresses"])


@router.get("")
def list_addresses(user: dict = Depends(require_user)):
    own = []
    for address in ADDRESSES:
        if address["owner"] == user["name"]:
            own.append(address)
    return own


@router.get("/{address_id}")
def get_address(address_id: int, user: dict = Depends(require_user)):
    address = find_record(ADDRESSES, address_id)
    if address is None:
        raise HTTPException(status_code=404, detail="No such address")
    if address["owner"] != user["name"]:
        raise HTTPException(status_code=404, detail="No such address")
    return address
