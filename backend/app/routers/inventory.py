from typing import List
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session, joinedload

from app.audit import record_audit
from app.database import get_db
from app.models import Depot, InventoryItem, User
from app.schemas import DepotOut, InventoryAdjustRequest, InventoryItemOut
from app.security import get_client_ip, get_current_user, require_roles

router = APIRouter(prefix="/api", tags=["inventory"])


@router.get("/depots", response_model=List[DepotOut])
def list_depots(
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return (
        db.query(Depot)
        .options(joinedload(Depot.inventory_items))
        .order_by(Depot.code)
        .all()
    )


@router.patch("/inventory/{item_id}", response_model=InventoryItemOut)
def adjust_inventory(
    item_id: int,
    payload: InventoryAdjustRequest,
    request: Request,
    user: User = Depends(require_roles(["commander", "operator"])),
    db: Session = Depends(get_db),
):
    item = db.query(InventoryItem).filter(InventoryItem.id == item_id).first()
    if not item:
        raise HTTPException(status_code=404, detail="Inventory item not found")

    new_qty = item.quantity_available + payload.delta
    if new_qty < 0:
        raise HTTPException(
            status_code=400,
            detail=f"Cannot reduce {item.resource_type} below 0 (available: {item.quantity_available})",
        )

    prev_qty = item.quantity_available
    item.quantity_available = new_qty

    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="INVENTORY_ADJUSTED",
        resource_type="inventory_item",
        resource_id=f"{item.depot_id}:{item.resource_type}",
        status="SUCCESS",
        ip_address=get_client_ip(request),
        details={
            "previous_available": prev_qty,
            "delta": payload.delta,
            "new_available": new_qty,
            "reason": payload.reason,
        },
    )
    db.commit()
    db.refresh(item)
    return item
