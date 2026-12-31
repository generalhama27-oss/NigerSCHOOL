import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pyotp
from cryptography.fernet import Fernet
from pwdlib import PasswordHash

from app.core.config import get_settings

_hasher = PasswordHash.recommended()  # Argon2id
# Hachage factice pour garder le même temps de réponse quand l'identifiant n'existe pas.
_DUMMY_HASH = _hasher.hash("mot-de-passe-factice")
STAFF_EXCLUDED_ROLES = {"parent", "student"}


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    return _hasher.verify(password, password_hash or _DUMMY_HASH) and password_hash is not None


def password_is_strong(password: str) -> bool:
    return len(password) >= 10 and len(set(password)) >= 5


def temporary_password() -> str:
    return secrets.token_urlsafe(9)  # 12 caractères


# --- jetons d'accès (JWT court) ---
def create_access_token(user_id: uuid.UUID, establishment_id: uuid.UUID, access_mode: str, must_change_password: bool) -> str:
    s = get_settings()
    now = datetime.now(timezone.utc)
    claims = {
        "sub": str(user_id), "est": str(establishment_id), "acc": access_mode, "pwd": must_change_password,
        "typ": "access", "iat": now, "exp": now + timedelta(minutes=s.access_token_minutes),
    }
    return jwt.encode(claims, s.jwt_secret.get_secret_value(), algorithm="HS256")


def decode_access_token(token: str) -> dict:
    claims = jwt.decode(token, get_settings().jwt_secret.get_secret_value(), algorithms=["HS256"],
                        options={"require": ["exp", "sub", "est"]})
    if claims.get("typ") != "access":
        raise jwt.InvalidTokenError("type de jeton inattendu")
    return claims


# --- jetons de renouvellement (opaques, hachés en base) ---
def new_refresh_token(establishment_id: uuid.UUID) -> tuple[str, str]:
    raw = f"{establishment_id}.{secrets.token_urlsafe(48)}"
    return raw, hash_token(raw)


def hash_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def establishment_of_refresh_token(raw: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(raw.split(".", 1)[0])
    except ValueError:
        return None


# --- code à usage unique (TOTP) ---
def _fernet() -> Fernet:
    return Fernet(get_settings().mfa_key.get_secret_value().encode())


def encrypt_secret(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt_secret(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()


def new_totp_secret() -> str:
    return pyotp.random_base32()


def totp_uri(secret: str, username: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=username, issuer_name=get_settings().otp_issuer)


def totp_step(secret: str, code: str) -> int | None:
    if not (code.isascii() and code.isdigit() and len(code) == 6):
        return None
    otp = pyotp.TOTP(secret)
    current = otp.timecode(datetime.now(timezone.utc))
    for step in (current + 1, current, current - 1):
        if secrets.compare_digest(otp.generate_otp(step), code):
            return step
    return None


def new_recovery_codes(n: int = 10) -> tuple[list[str], list[str]]:
    codes = [secrets.token_hex(5) for _ in range(n)]  # 10 caractères, 40 bits
    return codes, [hash_token(c) for c in codes]
