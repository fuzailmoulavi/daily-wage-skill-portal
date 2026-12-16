"""JWT authentication, password hashing, RBAC guards, rate limiting, and audit logging."""

import base64
from collections import defaultdict, deque
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import secrets
import time
from typing import Any

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.db.base import get_db
from app.db.models import Account, AuditLog, User


bearer_scheme = HTTPBearer(auto_error=False)
_RATE_BUCKETS: dict[str, deque[float]] = defaultdict(deque)


def _b64url_encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _b64url_decode(segment: str) -> bytes:
    padding = "=" * (-len(segment) % 4)
    return base64.urlsafe_b64decode((segment + padding).encode("ascii"))


def hash_password(password: str) -> str:
    """Hash a password or PIN with a random 16-byte salt using PBKDF2-HMAC-SHA256."""
    salt = secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000
    ).hex()
    return f"pbkdf2_sha256${salt}${digest}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify plaintext password against stored PBKDF2 hash in constant time."""
    try:
        scheme, salt, expected_hex = stored_hash.split("$", 2)
    except ValueError:
        return False
    if scheme != "pbkdf2_sha256":
        return False
    actual_hex = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000
    ).hex()
    return hmac.compare_digest(actual_hex, expected_hex)


def create_access_token(account: Account) -> str:
    """Issue a signed HS256 JWT containing account_id, user_id, and role."""
    now = datetime.now(timezone.utc)
    exp = now + timedelta(minutes=settings.jwt_expire_minutes)
    header = _b64url_encode(
        json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode("utf-8")
    )
    payload_dict: dict[str, Any] = {
        "sub": str(account.id),
        "user_id": account.user_id,
        "role": account.role,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    payload = _b64url_encode(
        json.dumps(payload_dict, separators=(",", ":")).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = hmac.new(
        settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    return f"{header}.{payload}.{_b64url_encode(sig)}"


def decode_access_token(token: str) -> dict[str, Any]:
    """Verify HS256 JWT signature and expiration, returning payload claims."""
    parts = token.split(".")
    if len(parts) != 3:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token format",
        )
    header_b64, payload_b64, sig_b64 = parts
    signing_input = f"{header_b64}.{payload_b64}".encode("ascii")
    expected_sig = hmac.new(
        settings.jwt_secret_key.encode("utf-8"), signing_input, hashlib.sha256
    ).digest()
    try:
        actual_sig = _b64url_decode(sig_b64)
        payload = json.loads(_b64url_decode(payload_b64).decode("utf-8"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Corrupt authentication token",
        ) from exc

    if not hmac.compare_digest(actual_sig, expected_sig):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication signature",
        )

    if int(payload.get("exp", 0)) < int(time.time()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token expired",
        )
    return payload


def _load_account(db: Session, account_id: int) -> Account | None:
    stmt = (
        select(Account)
        .where(Account.id == account_id)
        .options(
            selectinload(Account.user).selectinload(User.locality),
            selectinload(Account.worker_profile),
            selectinload(Account.employer_profile),
            selectinload(Account.client_profile),
            selectinload(Account.professional_profile),
        )
    )
    return db.scalar(stmt)


def get_optional_account(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Account | None:
    """Return authenticated Account if Bearer JWT is provided, else None."""
    if credentials is None:
        return None
    claims = decode_access_token(credentials.credentials)
    account_id = int(claims["sub"])
    account = _load_account(db, account_id)
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account no longer exists",
        )
    return account


def get_current_account(
    account: Account | None = Depends(get_optional_account),
) -> Account:
    """Require valid JWT authentication for protected endpoints."""
    if account is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Sign in or select a demo account.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return account


def require_roles(*allowed_roles: str) -> Callable[[Account], Account]:
    """Build a FastAPI dependency enforcing server-side RBAC role permissions."""

    def _dependency(account: Account = Depends(get_current_account)) -> Account:
        if account.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=(
                    f"Role '{account.role}' is not permitted for this action. "
                    f"Required: {', '.join(allowed_roles)}"
                ),
            )
        return account

    return _dependency


def enforce_rate_limit(request: Request, bucket_prefix: str = "global") -> None:
    """Lightweight sliding-window rate limiter keyed by client host and route bucket."""
    host = request.client.host if request.client else "unknown"
    key = f"{bucket_prefix}:{host}"
    now = time.monotonic()
    window = _RATE_BUCKETS[key]
    cutoff = now - 60.0
    while window and window[0] < cutoff:
        window.popleft()
    if len(window) >= settings.rate_limit_per_minute:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Rate limit exceeded. Please wait a moment and try again.",
        )
    window.append(now)


def record_audit(
    db: Session,
    *,
    account_id: int | None,
    action: str,
    resource_type: str,
    resource_id: int | None = None,
    detail: str | None = None,
) -> None:
    """Persist a security/marketplace audit log record in the active transaction."""
    db.add(
        AuditLog(
            account_id=account_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            detail=detail,
        )
    )
