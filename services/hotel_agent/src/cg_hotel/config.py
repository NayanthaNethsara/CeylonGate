from functools import lru_cache
from typing import Literal

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_CLIENT_SECRET = "cinnamon-dev-secret"
DEV_SESSION_SECRET = "local-development-secret-change-me-0123456789"
MIN_SECRET_LENGTH = 32
MIN_PASSWORD_LENGTH = 8


class HotelSettings(BaseSettings):
    """Cinnamon's own settings. It reads only HOTEL_* variables, never government ones."""

    model_config = SettingsConfigDict(
        env_prefix="HOTEL_",
        env_file=".env.hotel",
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    # How the agent itself signs in to CeylonGate (local dev gateway or Asgardeo). Guests never
    # use it: they sign in to Cinnamon only, with the demo login below.
    auth_provider: Literal["local", "wso2"] = "local"
    app_env: Literal["development", "production"] = "development"
    gateway_url: str = "http://localhost:8000"
    public_url: str = "http://localhost:8100"
    cors_origins: str = "http://localhost:3001"

    client_id: str = "cl_cinnamon_concierge_01"
    client_secret: str = DEV_CLIENT_SECRET
    agent_id: str = ""
    agent_secret: str = ""
    agent_redirect_uri: str = "http://localhost:8100/callback"
    web_client_id: str = "cinnamon-web"

    wso2_base_url: str = ""

    # Guest sign-in: one shared tester login from these settings, no accounts stored. The hotel
    # signs a short-lived session token itself; rotating the secret signs everyone out.
    session_secret: SecretStr = Field(
        default=SecretStr(DEV_SESSION_SECRET),
        validation_alias=AliasChoices("HOTEL_SESSION_SECRET", "HOTEL_LOCAL_JWT_SECRET"),
    )
    session_issuer: str = "cinnamon-concierge"
    session_minutes: int = Field(default=240, ge=5, le=720)
    demo_guest_email: str = "anna@example.de"
    demo_guest_name: str = "Anna Müller"
    # The one username and password handed to testers. Unset, nobody can sign in.
    demo_username: str = ""
    demo_password: SecretStr = SecretStr("")

    model: str = "gemma-4-31b-it"
    google_api_key: str = ""
    watch_events: bool = True
    fleet_pickup: str = "Cinnamon Citadel"
    # The fleet agent confirms a planned ride this many hours before pickup, not at booking.
    dispatch_window_hours: int = 36
    dispatch_interval_seconds: int = 60
    # Fallback poll for A2A tasks in case a webhook is lost. Webhooks arrive at once.
    task_poll_seconds: int = 120
    consent_poll_seconds: int = 10
    background_agents: bool = True
    # SQLite file that keeps trips and rides across restarts. Empty keeps them in memory.
    data_path: str = ""

    @model_validator(mode="after")
    def _refuse_unsafe_production(self) -> "HotelSettings":
        if self.app_env != "production":
            return self
        problems = []
        if self.auth_provider != "wso2":
            problems.append("HOTEL_AUTH_PROVIDER must be wso2 (the agent's CeylonGate sign-in)")
        if not self.wso2_base_url.startswith("https://"):
            problems.append("HOTEL_WSO2_BASE_URL must be an https URL")
        if self.client_secret in ("", DEV_CLIENT_SECRET):
            problems.append("HOTEL_CLIENT_SECRET must be set to the issued secret")
        secret = self.session_secret.get_secret_value()
        if secret == DEV_SESSION_SECRET or len(secret) < MIN_SECRET_LENGTH:
            problems.append(
                f"HOTEL_SESSION_SECRET must be a random {MIN_SECRET_LENGTH}+ characters"
            )
        if not self.demo_username.strip():
            problems.append("HOTEL_DEMO_USERNAME must be set")
        if len(self.demo_password.get_secret_value()) < MIN_PASSWORD_LENGTH:
            problems.append(
                f"HOTEL_DEMO_PASSWORD must be at least {MIN_PASSWORD_LENGTH} characters"
            )
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        if not origins or any(o == "*" or not o.startswith("https://") for o in origins):
            problems.append("HOTEL_CORS_ORIGINS must list https origins, never *")
        if problems:
            raise ValueError("Unsafe production settings: " + "; ".join(problems))
        return self


@lru_cache
def get_settings() -> HotelSettings:
    return HotelSettings()
