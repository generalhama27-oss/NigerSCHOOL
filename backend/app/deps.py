import uuid
from collections.abc import Iterator
from dataclasses import dataclass

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.context import access_mode
from app.core.security import STAFF_EXCLUDED_ROLES, decode_access_token
from app.db.models import Role, User, UserRole
from app.db.session import tenant_session

bearer = HTTPBearer(auto_error=False)


def unauthorized(code: str = "not_authenticated") -> HTTPException:
    return HTTPException(401, code, headers={"WWW-Authenticate": "Bearer"})


@dataclass
class Ctx:
    session: Session
    user: User
    roles: set[str]
    token_mode: str

    @property
    def is_staff(self) -> bool:
        return bool(self.roles - STAFF_EXCLUDED_ROLES)


def load_roles(session: Session, user_id: uuid.UUID) -> set[str]:
    return set(session.scalars(select(Role.code).join(UserRole, UserRole.role_id == Role.id).where(UserRole.user_id == user_id)))


def ctx_any(request: Request, creds: HTTPAuthorizationCredentials | None = Depends(bearer)) -> Iterator[Ctx]:
    """Utilisateur authentifié, même s'il doit encore changer son mot de passe. Une transaction par requête."""
    if creds is None:
        raise unauthorized()
    try:
        claims = decode_access_token(creds.credentials)
        user_id, est = uuid.UUID(claims["sub"]), uuid.UUID(claims["est"])
    except (jwt.PyJWTError, ValueError, KeyError):
        raise unauthorized("invalid_token")
    with tenant_session(est, user_id) as session:
        user = session.get(User, user_id)
        if user is None or not user.is_active or user.establishment_id != est or suspended(session,user_id):
            raise unauthorized("invalid_token")
        ctx = Ctx(session, user, load_roles(session, user_id), claims.get("acc", "local"))
        if "student" in ctx.roles and not get_settings().student_access_v2:
            raise HTTPException(403, "student_access_disabled")
        # À distance, le personnel doit avoir franchi l'étape du code à usage unique.
        if access_mode(request) == "remote" and ctx.is_staff and ctx.token_mode != "remote":
            raise unauthorized("remote_login_required")
        yield ctx


def ctx_ready(ctx: Ctx = Depends(ctx_any)) -> Ctx:
    if ctx.user.must_change_password:
        raise HTTPException(403, "password_change_required")
    return ctx


def require_roles(*codes: str):
    def checker(ctx: Ctx = Depends(ctx_ready)) -> Ctx:
        if not ctx.roles & set(codes):
            raise HTTPException(403, "forbidden")
        return ctx

    return checker


def suspended(session, uid):
    return session.scalar(text("""SELECT EXISTS(
        SELECT 1 FROM teachers WHERE user_id=:uid AND status<>'active'
        UNION ALL SELECT 1 FROM staff WHERE user_id=:uid AND status<>'active')"""), {"uid":uid})
