from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.config import get_settings
from app.database import get_db
from app.models import User, UserSession
from app.schemas import AuthSessionOut, LoginRequest, UserOut
from app.security import (
    SESSION_COOKIE_NAME,
    create_user_session,
    get_client_ip,
    get_current_session,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=AuthSessionOut)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    ip = get_client_ip(request)
    user = db.query(User).filter(User.username == payload.username).first()

    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        record_audit(
            db,
            actor_user_id=user.id if user else None,
            actor_username=payload.username,
            actor_role=user.role if user else "unknown",
            action="AUTH_LOGIN_FAILED",
            resource_type="session",
            status="FAILED",
            ip_address=ip,
            details={"reason": "Invalid credentials or inactive account"},
        )
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    raw_token, session = create_user_session(
        db,
        user=user,
        ip_address=ip,
        user_agent=request.headers.get("user-agent"),
    )
    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="AUTH_LOGIN_SUCCESS",
        resource_type="session",
        resource_id=str(session.id),
        status="SUCCESS",
        ip_address=ip,
        details={"role": user.role},
    )
    db.commit()

    settings = get_settings()
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=raw_token,
        httponly=True,
        samesite=settings.resq_cookie_samesite,
        secure=settings.resq_cookie_secure,
        max_age=settings.resq_session_ttl_hours * 3600,
        path="/",
    )

    return AuthSessionOut(
        user=UserOut.model_validate(user),
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
    )


@router.get("/me", response_model=AuthSessionOut)
def me(auth: tuple[User, UserSession] = Depends(get_current_session)):
    user, session = auth
    return AuthSessionOut(
        user=UserOut.model_validate(user),
        csrf_token=session.csrf_token,
        expires_at=session.expires_at,
    )


@router.post("/logout")
def logout(
    request: Request,
    response: Response,
    auth: tuple[User, UserSession] = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    user, session = auth
    session.revoked_at = datetime.now(timezone.utc)
    record_audit(
        db,
        actor_user_id=user.id,
        actor_username=user.username,
        actor_role=user.role,
        action="AUTH_LOGOUT",
        resource_type="session",
        resource_id=str(session.id),
        status="SUCCESS",
        ip_address=get_client_ip(request),
    )
    db.commit()
    settings = get_settings()
    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite=settings.resq_cookie_samesite,
        secure=settings.resq_cookie_secure,
    )
    return {"message": "Logged out"}
