from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from typing import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .config import SECRET_KEY, TOKEN_EXPIRE_HOURS
from .database import get_db
from .models import ActivityLog, Notification, Role, User

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_PERMISSIONS: dict[str, set[str]] = {
    "Super Admin": {"*"},
    "GRC Analyst": {
        "org:read",
        "asset:read",
        "asset:write",
        "risk:read",
        "risk:write",
        "compliance:read",
        "compliance:write",
        "control:read",
        "control:write",
        "evidence:read",
        "evidence:write",
        "policy:read",
        "policy:write",
        "remediation:read",
        "remediation:write",
        "ai:use",
        "ai:review",
        "report:read",
        "governance:read",
    },
    "Risk Manager": {
        "org:read",
        "asset:read",
        "risk:read",
        "risk:write",
        "risk:approve",
        "compliance:read",
        "control:read",
        "remediation:read",
        "remediation:write",
        "ai:use",
        "ai:review",
        "report:read",
        "governance:read",
    },
    "Internal Auditor": {
        "org:read",
        "asset:read",
        "risk:read",
        "compliance:read",
        "control:read",
        "control:test",
        "audit:read",
        "audit:write",
        "audit:verify",
        "evidence:read",
        "evidence:review",
        "policy:read",
        "remediation:read",
        "remediation:verify",
        "ai:use",
        "report:read",
        "governance:read",
    },
    "Compliance Officer": {
        "org:read",
        "asset:read",
        "risk:read",
        "compliance:read",
        "compliance:write",
        "control:read",
        "control:write",
        "evidence:read",
        "evidence:review",
        "policy:read",
        "policy:write",
        "policy:approve",
        "audit:read",
        "remediation:read",
        "ai:use",
        "ai:review",
        "report:read",
        "governance:read",
    },
    "IT Administrator": {
        "org:read",
        "asset:read",
        "asset:write",
        "risk:read",
        "control:read",
        "evidence:read",
        "evidence:write",
        "remediation:read",
        "remediation:write",
        "report:read",
    },
    "Control Owner": {
        "org:read",
        "asset:read",
        "risk:read",
        "compliance:read",
        "control:read",
        "control:write",
        "evidence:read",
        "evidence:write",
        "policy:read",
        "remediation:read",
        "remediation:write",
    },
    "Executive / CISO": {
        "org:read",
        "asset:read",
        "risk:read",
        "risk:approve",
        "compliance:read",
        "control:read",
        "audit:read",
        "evidence:read",
        "policy:read",
        "policy:approve",
        "remediation:read",
        "report:read",
        "governance:read",
    },
}


def hash_password(password: str) -> str:
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return base64.b64encode(salt + digest).decode("ascii")


def verify_password(password: str, stored: str) -> bool:
    raw = base64.b64decode(stored.encode("ascii"))
    salt, expected = raw[:16], raw[16:]
    actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return hmac.compare_digest(actual, expected)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(val: str) -> bytes:
    pad = "=" * (-len(val) % 4)
    return base64.urlsafe_b64decode((val + pad).encode("ascii"))


def create_access_token(user: User, role_name: str) -> str:
    header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode("utf-8"))
    now = int(time.time())
    payload = _b64url(
        json.dumps(
            {
                "sub": str(user.id),
                "email": user.email,
                "org_id": user.organization_id,
                "role": role_name,
                "iat": now,
                "exp": now + TOKEN_EXPIRE_HOURS * 3600,
            }
        ).encode("utf-8")
    )
    signing_input = f"{header}.{payload}".encode("ascii")
    sig = _b64url(hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def decode_access_token(token: str) -> dict:
    parts = token.split(".")
    if len(parts) != 3:
        raise ValueError("Invalid token structure")
    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected_sig = _b64url(hmac.new(SECRET_KEY.encode("utf-8"), signing_input, hashlib.sha256).digest())
    if not hmac.compare_digest(parts[2], expected_sig):
        raise ValueError("Invalid token signature")
    payload = json.loads(_b64url_decode(parts[1]).decode("utf-8"))
    if int(payload.get("exp", 0)) < int(time.time()):
        raise ValueError("Token expired")
    return payload


class AuthContext:
    def __init__(self, user: User, role_name: str, permissions: set[str]):
        self.user = user
        self.role_name = role_name
        self.permissions = permissions
        self.org_id = user.organization_id

    def has(self, permission: str) -> bool:
        return "*" in self.permissions or permission in self.permissions


def get_current_auth(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> AuthContext:
    if not credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")
    try:
        payload = decode_access_token(credentials.credentials)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Invalid token: {exc}") from exc

    user = db.get(User, int(payload["sub"]))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Inactive or missing user")

    role = db.get(Role, user.role_id)
    role_name = role.name if role else "Control Owner"
    perms = ROLE_PERMISSIONS.get(role_name, set())
    return AuthContext(user=user, role_name=role_name, permissions=perms)


def require_permission(permission: str) -> Callable[[AuthContext], AuthContext]:
    def dependency(ctx: AuthContext = Depends(get_current_auth)) -> AuthContext:
        if not ctx.has(permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.role_name}' lacks backend permission '{permission}'",
            )
        return ctx

    return dependency


def log_activity(db: Session, ctx: AuthContext, action: str, resource: str, details: str = "") -> None:
    db.add(
        ActivityLog(
            organization_id=ctx.org_id,
            actor_id=ctx.user.id,
            actor_email=ctx.user.email,
            actor_role=ctx.role_name,
            action=action,
            resource=resource,
            details=details,
        )
    )


def notify_org(db: Session, org_id: int, title: str, message: str, user_id: int | None = None) -> None:
    db.add(
        Notification(
            organization_id=org_id,
            user_id=user_id,
            title=title,
            message=message,
        )
    )
