"""Application settings, read from environment variables and an optional `.env` file.

Secrets are typed as `SecretStr` so they never appear in `repr()` or logs.
"""

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    magma_mode: Literal["live", "replay"] = "replay"
    magma_base_url: str = "https://vsi.esdm.go.id/data"
    magma_app_id: SecretStr | None = None
    magma_secret_key: SecretStr | None = None
    magma_token: SecretStr | None = None

    db_path: str = "rantai.db"
    # Required by the API process at startup (validated there); the worker does not need it.
    jwt_secret: SecretStr | None = None
    sms_gateway_token: SecretStr | None = None
    delivery_mode: Literal["demo", "live"] = "demo"
    watched_volcanoes: Annotated[list[str], NoDecode] = ["MER", "SLA"]

    ntfy_url: str | None = None
    ntfy_publish_token: SecretStr | None = None
    public_base_url: str = "http://localhost:5173"

    admin_password: SecretStr | None = None
    juri_password: SecretStr | None = None

    @field_validator("watched_volcanoes", mode="before")
    @classmethod
    def _split_csv(cls, value: object) -> object:
        if isinstance(value, str):
            return [code.strip().upper() for code in value.split(",") if code.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
