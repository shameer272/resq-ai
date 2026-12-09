import json
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import AuditLog, User
from app.schemas import AuditLogOut
from app.security import get_current_user

router = APIRouter(prefix="/api/audit", tags=["audit"])


@router.get("", response_model=List[AuditLogOut])
def list_audit_logs(
    action: Optional[str] = Query(default=None, max_length=64),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=24),
    limit: int = Query(default=100, ge=1, le=300),
    _user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action.ilike(f"%{action}%"))
    if status_filter:
        q = q.filter(AuditLog.status == status_filter.upper())
    rows = q.order_by(AuditLog.id.desc()).limit(limit).all()

    out: List[AuditLogOut] = []
    for r in rows:
        try:
            details = json.loads(r.details_json or "{}")
        except json.JSONDecodeError:
            details = {}
        out.append(
            AuditLogOut(
                id=r.id,
                actor_username=r.actor_username,
                actor_role=r.actor_role,
                action=r.action,
                resource_type=r.resource_type,
                resource_id=r.resource_id,
                status=r.status,
                ip_address=r.ip_address,
                details=details,
                created_at=r.created_at,
            )
        )
    return out
