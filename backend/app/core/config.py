from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="NS_", env_file=".env", extra="ignore")

    # Connexion de l'API : compte ns_api (membre de ns_app), soumis à l'isolation par établissement.
    database_url: str
    # Connexion propriétaire : migrations et commandes d'administration uniquement.
    owner_database_url: str | None = None
    jwt_secret: SecretStr
    mfa_key: SecretStr  # clé Fernet (32 octets en base64) qui chiffre les secrets du code à usage unique
    access_token_minutes: int = 15
    refresh_token_days: int = 14
    max_failed_logins: int = 5
    lockout_minutes: int = 15
    otp_issuer: str = "NIGER SCHOOL"
    docs_enabled: bool = False
    student_access_v2: bool = False


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
