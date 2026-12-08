import secrets
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class RideSettings(BaseSettings):
    """Uber's own settings. It reads only RIDE_* variables, never government ones."""

    model_config = SettingsConfigDict(
        env_prefix="RIDE_", env_file=".env.ride", env_file_encoding="utf-8", extra="ignore"
    )

    auth_provider: Literal["local", "wso2"] = "local"
    gateway_url: str = "http://localhost:8000"
    public_url: str = "http://localhost:8200"
    cors_origins: str = "http://localhost:3002"
    watch_events: bool = True

    client_id: str = "cl_uber_rides_01"
    client_secret: str = "uber-dev-secret"
    web_client_id: str = "uber-web"
    partner_keys: str = "cinnamon-life:cinnamon-uber-dev-key"

    wso2_base_url: str = ""
    local_jwt_secret: str = "local-development-secret-change-me-0123456789"
    local_jwt_issuer: str = "ceylongate-local"

    model: str = "gemma-4-31b-it"
    google_api_key: str = ""

    def partner_for_key(self, key: str) -> str | None:
        """The business partner a ride API key belongs to ("name:key,name:key")."""
        for entry in self.partner_keys.split(","):
            name, _, secret = entry.strip().partition(":")
            if name and secret and secrets.compare_digest(secret, key):
                return name
        return None

    @property
    def wso2_jwks_url(self) -> str:
        return f"{self.wso2_base_url.rstrip('/')}/oauth2/jwks"

    @property
    def wso2_issuer(self) -> str:
        return f"{self.wso2_base_url.rstrip('/')}/oauth2/token"


@lru_cache
def get_settings() -> RideSettings:
    return RideSettings()
