import json
from typing import Any, Dict, Optional
from sqlalchemy.orm import Session
from app.models import AuditLog


def record_audit(
    db: Session,
    *,
    actor_user_id: Optional[int],
    actor_username: str,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    status: str = "SUCCESS",
    ip_address: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    entry = AuditLog(
        actor_user_id=actor_user_id,
        actor_username=actor_username,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        status=status,
        ip_address=ip_address,
        details_json=json.dumps(details or {}, default=str),
    )
    db.add(entry)
    return entry
