import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.context import access_mode, client_ip
from app.core.security import (STAFF_EXCLUDED_ROLES, create_access_token, decrypt_secret, encrypt_secret,
                               establishment_of_refresh_token, hash_password, hash_token, new_recovery_codes,
                               new_refresh_token, new_totp_secret, password_is_strong, totp_uri, verify_password,
                               totp_step)
from app.db.models import LoginEvent, RefreshToken, User, UserMfa
from app.db.session import get_engine, tenant_session
from app.deps import Ctx, ctx_any, ctx_ready, load_roles, suspended, unauthorized
from app.schemas import (ChangePasswordIn, LoginIn, MfaEnableIn, MfaSetupOut, RecoveryCodesOut, RefreshIn,
                         TokenOut)

router = APIRouter(prefix="/auth", tags=["auth"])
INVALID = "invalid_credentials"


def _now() -> datetime:
    return datetime.now(timezone.utc)


def issue_tokens(s: Session, user: User, roles: set[str], mode: str) -> TokenOut:
    settings = get_settings()
    raw, hashed = new_refresh_token(user.establishment_id)
    s.add(RefreshToken(user_id=user.id, token_hash=hashed, access_mode=mode,
                       expires_at=_now() + timedelta(days=settings.refresh_token_days)))
    return TokenOut(access_token=create_access_token(user.id, user.establishment_id, mode, user.must_change_password),
                    refresh_token=raw, must_change_password=user.must_change_password,
                    roles=sorted(roles), access_mode=mode)


def check_otp(mfa: UserMfa, code: str) -> bool:
    code = code.strip()
    step = totp_step(decrypt_secret(mfa.secret_encrypted), code)
    if step is not None:
        if mfa.last_totp_step is not None and step <= mfa.last_totp_step:
            return False
        mfa.last_totp_step = step
        return True
    hashed = hash_token(code.lower())
    if hashed in (mfa.recovery_codes_hash or []):  # code de secours : valable une seule fois
        mfa.recovery_codes_hash = [h for h in mfa.recovery_codes_hash if h != hashed]
        return True
    return False


def _attempt(row, body: LoginIn, mode: str, ip: str | None) -> TokenOut | HTTPException:
    """Retourne le résultat au lieu de lever l'erreur : les échecs doivent être enregistrés avant de répondre."""
    settings = get_settings()
    with tenant_session(row.establishment_id, row.id) as s:
        last_ok = s.scalar(select(func.max(LoginEvent.created_at)).where(LoginEvent.user_id == row.id, LoginEvent.succeeded))
        since = max(_now() - timedelta(minutes=settings.lockout_minutes), last_ok or datetime.min.replace(tzinfo=timezone.utc))
        failures = s.scalar(select(func.count()).select_from(LoginEvent).where(
            LoginEvent.user_id == row.id, LoginEvent.succeeded.is_(False), LoginEvent.created_at > since))
        if failures >= settings.max_failed_logins:
            return HTTPException(429, "too_many_attempts")
        if not (verify_password(body.password, row.password_hash) and row.is_active and not suspended(s,row.id)):
            s.add(LoginEvent(user_id=row.id, succeeded=False, ip_address=ip))
            return HTTPException(401, INVALID)
        user = s.get(User, row.id)
        roles = load_roles(s, row.id)
        if "student" in roles and not get_settings().student_access_v2:
            return HTTPException(403, "student_access_disabled")
        if mode == "remote" and roles - STAFF_EXCLUDED_ROLES:
            mfa = s.get(UserMfa, row.id, with_for_update=True)
            if mfa is None or mfa.enabled_at is None:
                return HTTPException(403, "mfa_enrollment_required")  # l'inscription se fait sur place
            if not body.otp:
                return HTTPException(401, "otp_required")
            if not check_otp(mfa, body.otp):
                s.add(LoginEvent(user_id=row.id, succeeded=False, ip_address=ip))
                return HTTPException(401, "invalid_otp")
        user.last_login_at = _now()
        s.add(LoginEvent(user_id=row.id, succeeded=True, ip_address=ip))
        return issue_tokens(s, user, roles, mode)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, request: Request) -> TokenOut:
    with Session(get_engine()) as s:  # auth_lookup est la seule lecture possible avant de connaître l'établissement
        row = s.execute(text("SELECT id, establishment_id, password_hash, is_active FROM auth_lookup(:u)"), {"u": body.username}).first()
    if row is None:
        verify_password(body.password, None)
        raise HTTPException(401, INVALID)
    if row.establishment_id is None:
        raise HTTPException(403, "platform_account_not_supported")
    result = _attempt(row, body, access_mode(request), client_ip(request))
    if isinstance(result, HTTPException):
        raise result
    return result


@router.post("/refresh", response_model=TokenOut)
def refresh(body: RefreshIn, request: Request) -> TokenOut:
    est = establishment_of_refresh_token(body.refresh_token)
    if est is None:
        raise unauthorized("invalid_token")
    result = _rotate(est, body.refresh_token, access_mode(request))
    if isinstance(result, HTTPException):
        raise result
    return result


def _rotate(est: uuid.UUID, raw: str, request_mode: str) -> TokenOut | HTTPException:
    with tenant_session(est) as s:
        rt = s.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)).with_for_update())
        if rt is None:
            return unauthorized("invalid_token")
        if rt.revoked_at is not None:  # jeton déjà utilisé : on suppose un vol et on ferme toutes les sessions
            s.execute(update(RefreshToken).where(RefreshToken.user_id == rt.user_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=func.now()))
            return unauthorized("refresh_reuse_detected")
        user = s.get(User, rt.user_id)
        if rt.expires_at < _now() or user is None or not user.is_active or suspended(s,user.id):
            return unauthorized("invalid_token")
        roles = load_roles(s, user.id)
        if "student" in roles and not get_settings().student_access_v2:
            return HTTPException(403, "student_access_disabled")
        if request_mode == "remote" and roles - STAFF_EXCLUDED_ROLES and rt.access_mode != "remote":
            return unauthorized("remote_login_required")
        rt.revoked_at = _now()
        return issue_tokens(s, user, roles, rt.access_mode)


@router.post("/logout", status_code=204)
def logout(body: RefreshIn) -> Response:
    est = establishment_of_refresh_token(body.refresh_token)
    if est is not None:
        with tenant_session(est) as s:
            s.execute(update(RefreshToken).where(RefreshToken.token_hash == hash_token(body.refresh_token), RefreshToken.revoked_at.is_(None))
                      .values(revoked_at=func.now()))
    return Response(status_code=204)


@router.post("/change-password", response_model=TokenOut)
def change_password(body: ChangePasswordIn, ctx: Ctx = Depends(ctx_any)) -> TokenOut:
    user, s = ctx.user, ctx.session
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(401, "invalid_current_password")
    if not password_is_strong(body.new_password) or body.new_password == body.current_password:
        raise HTTPException(422, "weak_password")
    user.password_hash = hash_password(body.new_password)  # le déclencheur lève l'obligation de changement
    s.flush()
    s.execute(update(RefreshToken).where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None)).values(revoked_at=func.now()))
    s.refresh(user)
    return issue_tokens(s, user, ctx.roles, ctx.token_mode)


@router.post("/mfa/setup", response_model=MfaSetupOut)
def mfa_setup(request: Request, ctx: Ctx = Depends(ctx_ready)) -> MfaSetupOut:
    if access_mode(request) != "local":
        raise HTTPException(403, "mfa_setup_requires_local_network")
    if not ctx.is_staff:
        raise HTTPException(403, "forbidden")
    existing = ctx.session.get(UserMfa, ctx.user.id, with_for_update=True)
    if existing and existing.enabled_at:
        raise HTTPException(409, "mfa_already_enabled")
    secret = new_totp_secret()
    if existing:
        existing.secret_encrypted = encrypt_secret(secret)
    else:
        ctx.session.add(UserMfa(user_id=ctx.user.id, secret_encrypted=encrypt_secret(secret), recovery_codes_hash=[]))
    return MfaSetupOut(secret=secret, otpauth_uri=totp_uri(secret, ctx.user.username))


@router.post("/mfa/enable", response_model=RecoveryCodesOut)
def mfa_enable(body: MfaEnableIn, request: Request, ctx: Ctx = Depends(ctx_ready)) -> RecoveryCodesOut:
    if access_mode(request) != "local":
        raise HTTPException(403, "mfa_setup_requires_local_network")
    mfa = ctx.session.get(UserMfa, ctx.user.id, with_for_update=True)
    if mfa is None or mfa.enabled_at is not None:
        raise HTTPException(409, "mfa_setup_required")
    if not check_otp(mfa, body.code):
        raise HTTPException(422, "invalid_code")
    codes, hashes = new_recovery_codes()
    mfa.recovery_codes_hash = hashes
    mfa.enabled_at = _now()
    return RecoveryCodesOut(recovery_codes=codes)
