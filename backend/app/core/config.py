from functools import lru_cache
from typing import Literal

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_JWT_SECRET = "dev-only-jwt-secret-change-me-0123456789abcdef"  # noqa: S105 - refused outside development
# 32 bytes in base64. Refused outside development.
DEV_FIELD_KEY = "ZGV2LW9ubHktZmllbGQta2V5LWNoYW5nZS1tZS0wMTI="
DEV_TOKEN_PEPPER = "dev-only-token-pepper-change-me"  # noqa: S105 - refused outside development

Environment = Literal["development", "test", "homologation", "production"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="MER_", extra="ignore")

    environment: Environment = "development"
    database_url: str = "postgresql+psycopg://mer:mer@127.0.0.1:5432/mer"
    redis_url: str = "redis://127.0.0.1:6379/0"
    public_url: str = "http://localhost:3000"
    timezone: str = "America/Sao_Paulo"

    jwt_secret: SecretStr = SecretStr(DEV_JWT_SECRET)
    access_token_minutes: int = 15
    refresh_token_days: int = 30
    cookie_secure: bool = False

    # Envelope encryption for sensitive fields (ADR 0009). Base64 of 32 bytes.
    field_encryption_key: SecretStr = SecretStr(DEV_FIELD_KEY)
    field_encryption_key_id: str = "k1"
    # Mixed into every stored token hash, so a leaked table is useless on its own.
    token_pepper: SecretStr = SecretStr(DEV_TOKEN_PEPPER)
    # Signs event ticket QR codes and "my tickets" links. Copy EVENTMER's QR_SECRET here on the
    # migration day so the links already sent keep working; empty derives one from the JWT secret.
    events_qr_secret: SecretStr = SecretStr("")
    # Pix key of the church (ADR 0011): CNPJ digits, name and city as the bank apps show them.
    pix_key: str = "32075447000116"
    pix_name: str = "ESTABELECENDO O REINO"
    pix_city: str = "SAO PAULO"

    # YouVersion Platform (NVI text inside the app). Empty key = off: the app keeps only the "Ler na NVI" link.
    # The key goes in the server environment (MER_YVP_APP_KEY), never in the code or in a chat.
    yvp_app_key: SecretStr = SecretStr("")
    yvp_base_url: str = "https://api.youversion.com/v1"

    login_code_minutes: int = 10
    login_code_max_attempts: int = 5
    login_requests_per_email: int = 5
    login_requests_per_ip: int = 20
    login_window_minutes: int = 15

    ratelimit_backend: Literal["redis", "memory"] = "redis"

    email_backend: Literal["console", "memory", "smtp"] = "console"
    email_from: str = "Ministério Estabelecendo o Reino <nao-responda@estabelecendooreino.com>"
    email_reply_to: str = "contato@estabelecendooreino.com"
    smtp_host: str = "smtp.hostinger.com"
    smtp_port: int = 465
    smtp_username: str = ""
    smtp_password: SecretStr = SecretStr("")
    smtp_use_ssl: bool = True
    # ADR 0010: the system uses at most half of the mailbox's 3,000 daily sends.
    email_daily_cap: int = 1500
    # Homologation sends only to these addresses (comma separated). Empty means everyone.
    email_allowlist: str = ""
    # Bounces (ADR 0010): a filter in the mailbox moves them to this folder; the worker reads it by IMAP.
    imap_host: str = "imap.hostinger.com"
    imap_port: int = 993
    bounce_folder: str = "Devolucoes"

    # Web Push (F1-32). Generate with `python -m app.cli vapid-keys`; empty turns push off.
    vapid_public_key: str = ""
    vapid_private_key: SecretStr = SecretStr("")
    vapid_subject: str = "mailto:contato@estabelecendooreino.com"

    google_client_id: str = ""
    google_client_secret: SecretStr = SecretStr("")

    sentry_dsn: str = ""

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def allowlist(self) -> set[str]:
        return {e.strip().lower() for e in self.email_allowlist.split(",") if e.strip()}

    @property
    def google_enabled(self) -> bool:
        return bool(self.google_client_id and self.google_client_secret.get_secret_value())

    @model_validator(mode="after")
    def refuse_dev_secrets_outside_dev(self) -> "Settings":
        if self.environment in ("homologation", "production"):
            dev_values = {
                "MER_JWT_SECRET": (self.jwt_secret, DEV_JWT_SECRET),
                "MER_FIELD_ENCRYPTION_KEY": (self.field_encryption_key, DEV_FIELD_KEY),
                "MER_TOKEN_PEPPER": (self.token_pepper, DEV_TOKEN_PEPPER),
            }
            unsafe = [name for name, (value, dev) in dev_values.items() if value.get_secret_value() == dev]
            if unsafe:
                raise ValueError(f"Defina segredos próprios para {self.environment}: {', '.join(unsafe)}")
            if not self.cookie_secure:
                raise ValueError("MER_COOKIE_SECURE precisa ser true fora do desenvolvimento")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
