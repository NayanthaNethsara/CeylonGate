from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class HotelSettings(BaseSettings):
    """Cinnamon's own settings. It reads only HOTEL_* variables, never government ones."""

    model_config = SettingsConfigDict(
        env_prefix="HOTEL_", env_file=".env.hotel", env_file_encoding="utf-8", extra="ignore"
    )

    auth_provider: Literal["local", "wso2"] = "local"
    app_env: Literal["development", "production"] = "development"
    gateway_url: str = "http://localhost:8000"
    public_url: str = "http://localhost:8100"
    cors_origins: str = "http://localhost:3001"

    client_id: str = "cl_cinnamon_concierge_01"
    client_secret: str = "cinnamon-dev-secret"
    agent_id: str = ""
    agent_secret: str = ""
    agent_redirect_uri: str = "http://localhost:8100/callback"
    web_client_id: str = "cinnamon-web"

    wso2_base_url: str = ""
    local_jwt_secret: str = "local-development-secret-change-me-0123456789"
    local_jwt_issuer: str = "ceylongate-local"

    model: str = "gemma-4-31b-it"
    google_api_key: str = ""
    watch_events: bool = True
    fleet_pickup: str = "Cinnamon Citadel"

    @property
    def wso2_jwks_url(self) -> str:
        return f"{self.wso2_base_url.rstrip('/')}/oauth2/jwks"

    @property
    def wso2_issuer(self) -> str:
        return f"{self.wso2_base_url.rstrip('/')}/oauth2/token"


@lru_cache
def get_settings() -> HotelSettings:
    return HotelSettings()
