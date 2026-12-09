import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Deque, Dict, Iterable, Optional, Tuple

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.audit import record_audit
from app.config import get_settings
from app.database import get_db
from app.models import User, UserSession

SESSION_COOKIE_NAME = "resq_session"
CSRF_HEADER_NAME = "x-csrf-token"
PBKDF2_ITERATIONS = 600_000


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iter_str, salt_hex, hash_hex = stored_hash.split("$", 3)
        if algorithm != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
    except (ValueError, TypeError):
        return False

    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return hmac.compare_digest(actual, expected)


def hash_session_token(raw_token: str) -> str:
    secret = get_settings().resq_secret_key.encode("utf-8")
    return hmac.new(secret, raw_token.encode("utf-8"), hashlib.sha256).hexdigest()


def create_user_session(
    db: Session,
    user: User,
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> Tuple[str, UserSession]:
    settings = get_settings()
    raw_token = secrets.token_urlsafe(32)
    csrf_token = secrets.token_urlsafe(24)
    expires_at = datetime.now(timezone.utc) + timedelta(hours=settings.resq_session_ttl_hours)

    session = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_token),
        csrf_token=csrf_token,
        ip_address=ip_address,
        user_agent=(user_agent or "")[:256],
        expires_at=expires_at,
    )
    db.add(session)
    db.flush()
    return raw_token, session


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
) -> Tuple[User, UserSession]:
    raw_token = request.cookies.get(SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
        )

    token_hash = hash_session_token(raw_token)
    session = (
        db.query(UserSession)
        .filter(UserSession.token_hash == token_hash, UserSession.revoked_at.is_(None))
        .first()
    )
    if not session:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or revoked session",
        )

    if _ensure_utc(session.expires_at) <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired",
        )

    user = db.query(User).filter(User.id == session.user_id, User.is_active.is_(True)).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive or missing",
        )

    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        provided_csrf = request.headers.get(CSRF_HEADER_NAME)
        if not provided_csrf or not hmac.compare_digest(provided_csrf, session.csrf_token):
            record_audit(
                db,
                actor_user_id=user.id,
                actor_username=user.username,
                actor_role=user.role,
                action="CSRF_CHECK_FAILED",
                resource_type="session",
                resource_id=str(session.id),
                status="DENIED",
                ip_address=get_client_ip(request),
                details={"path": request.url.path, "method": request.method},
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or missing CSRF token",
            )

    return user, session


def get_current_user(
    auth: Tuple[User, UserSession] = Depends(get_current_session),
) -> User:
    return auth[0]


def require_roles(allowed_roles: Iterable[str]):
    allowed_set = set(allowed_roles)

    def _dependency(
        request: Request,
        auth: Tuple[User, UserSession] = Depends(get_current_session),
        db: Session = Depends(get_db),
    ) -> User:
        user, _ = auth
        if user.role not in allowed_set:
            record_audit(
                db,
                actor_user_id=user.id,
                actor_username=user.username,
                actor_role=user.role,
                action="AUTHORIZATION_DENIED",
                resource_type="endpoint",
                resource_id=request.url.path,
                status="DENIED",
                ip_address=get_client_ip(request),
                details={
                    "method": request.method,
                    "required_roles": sorted(allowed_set),
                    "actual_role": user.role,
                },
            )
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{user.role}' is not authorized for this operation",
            )
        return user

    return _dependency


class SlidingWindowRateLimiter:
    """Thread-safe in-memory sliding-window rate limiter per (ip, bucket)."""

    def __init__(self) -> None:
        self._hits: Dict[Tuple[str, str], Deque[float]] = defaultdict(deque)
        self._lock = Lock()

    def check(self, key: Tuple[str, str], limit: int, window_seconds: int = 60) -> Tuple[bool, int, int]:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] <= cutoff:
                q.popleft()
            if len(q) >= limit:
                retry_after = max(1, int(window_seconds - (now - q[0])) + 1)
                return False, 0, retry_after
            q.append(now)
            remaining = max(0, limit - len(q))
            return True, remaining, 0

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowRateLimiter()
