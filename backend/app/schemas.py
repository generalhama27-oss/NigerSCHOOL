import uuid

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=80)
    password: str = Field(min_length=1, max_length=200)
    otp: str | None = Field(default=None, max_length=20)


class RefreshIn(BaseModel):
    refresh_token: str = Field(max_length=300)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(max_length=200)
    new_password: str = Field(max_length=200)


class TokenOut(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    must_change_password: bool
    roles: list[str]
    access_mode: str


class MeOut(BaseModel):
    id: uuid.UUID
    username: str
    establishment_id: uuid.UUID
    roles: list[str]
    preferred_language: str
    mfa_enabled: bool


class MfaSetupOut(BaseModel):
    secret: str
    otpauth_uri: str


class MfaEnableIn(BaseModel):
    code: str = Field(max_length=10)


class RecoveryCodesOut(BaseModel):
    recovery_codes: list[str]


class TemporaryPasswordOut(BaseModel):
    temporary_password: str
    must_change_password: bool = True
