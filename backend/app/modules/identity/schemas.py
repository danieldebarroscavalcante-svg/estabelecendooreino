from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class CodeRequest(BaseModel):
    email: EmailStr


class CodeVerify(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6, pattern=r"^\d{6}$")


class LinkVerify(BaseModel):
    token: str = Field(min_length=20, max_length=200)


class AuthStep(BaseModel):
    next: Literal["session", "mfa", "mfa_setup", "register"]
    email: str | None = None
    name: str | None = None


class Registration(BaseModel):
    full_name: str = Field(min_length=3, max_length=150)
    document_ids: list[int]
    consents: dict[str, bool]
    # Own accounts are for people of 18 or more; younger ones are registered by a parent in the family.
    adult: bool = False


class MfaCode(BaseModel):
    code: str = Field(min_length=6, max_length=12)


class MfaSetup(BaseModel):
    secret: str
    otpauth_uri: str
    qr_svg: str


class RecoveryCodes(BaseModel):
    recovery_codes: list[str]


class RoleOut(BaseModel):
    key: str
    scope_type: str
    scope_id: int | None


class Me(BaseModel):
    account_id: str
    email: str
    name: str
    status: str
    roles: list[str]
    roles_waiting_mfa: list[str]
    permissions: dict[str, list[str]]
    mfa_enabled: bool
    mfa_verified: bool
    recovery_codes_left: int
    legal_pending: list[int]
    consents_missing: list[str]
