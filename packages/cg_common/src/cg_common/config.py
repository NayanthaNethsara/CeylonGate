from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ModelRole = Literal["SOVEREIGN", "OFFICER", "CITIZEN", "PARTNER"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "production"] = "development"
    database_url: str = "postgresql+asyncpg://ceylongate:ceylongate_dev@localhost:5432/ceylongate"
    cache_url: str = "redis://localhost:6379/0"

    auth_provider: Literal["wso2", "local"] = "local"
    wso2_base_url: str = ""
    wso2_jwks_url: str = ""
    wso2_issuer: str = ""
    wso2_mcp_resource: str = "http://localhost:8000/mcp"
    wso2_mcp_audience_check: bool = False
    wso2_ceylongate_client_id: str = "ceylongate-web"
    wso2_staff_client_id: str = ""
    wso2_cinnamon_client_id: str = "cinnamon-web"
    staff_mfa_methods: str = "totp,otp,mfa,smsotp,emailotp"
    staff_mfa_required: bool = True
    wso2_jwks_cache_ttl_seconds: int = 300
    local_jwt_secret: str = "local-development-secret-change-me-0123456789"
    local_jwt_issuer: str = "ceylongate-local"

    internal_service_token: str = "local-internal-token"
    pii_hash_key: str = "local-pii-hash-key"
    gov_signing_key: str = ""
    gov_signing_key_id: str = "cg-gov-1"

    gateway_url: str = "http://localhost:8000"
    sandboxes_url: str = "http://localhost:8010"
    sovereign_agent_url: str = "http://localhost:8020"
    gov_portal_api_url: str = "http://localhost:8030"
    public_gateway_url: str = "http://localhost:8000"
    gov_web_url: str = "http://localhost:3000"
    hotel_agent_url: str = "http://localhost:8100"
    public_hotel_agent_url: str = "http://localhost:8100"
    hotel_client_id: str = "cl_cinnamon_concierge_01"
    hotel_client_secret: str = "cinnamon-dev-secret"
    hotel_agent_id: str = ""
    hotel_agent_secret: str = ""
    hotel_agent_redirect_uri: str = "http://localhost:8100/callback"
    cors_origins: str = "http://localhost:3000,http://localhost:3001"

    sovereign_model_provider: Literal["gemini", "vllm"] = "gemini"
    sovereign_model: str = "gemma-4-31b-it"
    sovereign_model_url: str = ""
    officer_model_provider: Literal["gemini", "vllm"] = "gemini"
    officer_model: str = "gemma-4-31b-it"
    officer_model_url: str = ""
    citizen_model_provider: Literal["gemini", "vllm"] = "gemini"
    citizen_model: str = "gemma-4-31b-it"
    citizen_model_url: str = ""
    partner_model: str = "gemma-4-31b-it"
    google_api_key: str = ""

    model_armor_enabled: bool = False
    model_armor_project: str = ""
    model_armor_location: str = "us-central1"
    model_armor_template_id: str = ""
    citizen_session_ttl_seconds: int = 1800
    citizen_max_tool_calls_per_turn: int = 10
    citizen_max_loop_iterations: int = 2
    citizen_recent_message_window: int = 6

    otel_exporter_otlp_endpoint: str = ""

    @property
    def resolved_cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_wso2_jwks_url(self) -> str:
        if self.wso2_jwks_url:
            return self.wso2_jwks_url
        return f"{self.wso2_base_url.rstrip('/')}/oauth2/jwks" if self.wso2_base_url else ""

    @property
    def resolved_wso2_issuer(self) -> str:
        if self.wso2_issuer:
            return self.wso2_issuer
        return f"{self.wso2_base_url.rstrip('/')}/oauth2/token" if self.wso2_base_url else ""

    def production_problems(self) -> list[str]:
        problems = []
        if self.auth_provider != "wso2":
            problems.append("AUTH_PROVIDER must be wso2")
        for name in ("internal_service_token", "pii_hash_key"):
            value = getattr(self, name)
            if value == type(self).model_fields[name].default or value.startswith("change-me"):
                problems.append(f"{name.upper()} must be set to a secret value")
        if not self.gov_signing_key:
            problems.append("GOV_SIGNING_KEY must be set")
        if not self.staff_mfa_required:
            problems.append("STAFF_MFA_REQUIRED must be true")
        return problems

    def model_provider(self, role: ModelRole) -> str:
        if role == "PARTNER":
            return "gemini"
        return getattr(self, f"{role.lower()}_model_provider")

    def model_name(self, role: ModelRole) -> str:
        return getattr(self, f"{role.lower()}_model")

    def model_url(self, role: ModelRole) -> str:
        return "" if role == "PARTNER" else getattr(self, f"{role.lower()}_model_url")


@lru_cache
def get_settings() -> Settings:
    return Settings()
