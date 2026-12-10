from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

ModelRole = Literal["SOVEREIGN", "OFFICER", "CITIZEN"]

# The internal secrets each service holds. A service gets its own token to send, the tokens of
# the services allowed to call it, and the portal's identity key (private to sign, public to check).
SERVICE_SECRETS: dict[str, tuple[str, ...]] = {
    "gateway": (
        "internal_token_gateway",
        "internal_token_portal",
        "internal_token_sovereign",
        "portal_identity_public_key",
    ),
    "sandboxes": ("internal_token_gateway",),
    "sovereign-agent": (
        "internal_token_sovereign",
        "internal_token_portal",
        "internal_token_gateway",
        "portal_identity_public_key",
    ),
    "gov-portal-api": ("internal_token_portal", "internal_token_gateway", "portal_identity_key"),
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["development", "production"] = "development"
    database_url: str = "postgresql+asyncpg://ceylongate:ceylongate_dev@localhost:5432/ceylongate"
    cache_url: str = "redis://localhost:6379/0"
    # Background jobs run inside the API process when true (local dev). Compose sets it to false
    # on API containers and runs each service's jobs in a worker container instead.
    run_workers: bool = True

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

    internal_token_portal: str = "local-portal-token"
    internal_token_gateway: str = "local-gateway-token"
    internal_token_sovereign: str = "local-sovereign-token"
    portal_identity_key: str = ""
    portal_identity_public_key: str = ""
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
    hotel_client_id: str = "cl_cinnamon_concierge_01"
    hotel_agent_id: str = ""
    cors_origins: str = "http://localhost:3000,http://localhost:3001"

    ai_stack: Literal["self_hosted", "google"] = "self_hosted"
    sovereign_model_provider: Literal["gemini", "vllm"] | None = None
    sovereign_model: str = "gemma-4-31b-it"
    sovereign_model_url: str = ""
    officer_model_provider: Literal["gemini", "vllm"] | None = None
    officer_model: str = "gemma-4-31b-it"
    officer_model_url: str = ""
    citizen_model_provider: Literal["gemini", "vllm"] | None = None
    citizen_model: str = "gemma-4-31b-it"
    citizen_voice_model: str = "gemini-2.5-flash"
    citizen_model_url: str = ""
    vllm_base_url: str = "http://vllm:8000/v1"
    stt_model_url: str = "http://gemma-audio:8001/v1"
    stt_model: str = "gemma-4-e4b-it"
    whisper_url: str = ""
    shieldgemma_url: str = "http://shieldgemma:8003/v1"
    shieldgemma_model: str = "shieldgemma-9b"
    shieldgemma_fail_closed: bool = True
    tts_provider: Literal["auto", "espeak", "google"] = "auto"
    google_tts_api_key: str = ""
    google_api_key: str = ""

    model_armor_enabled: bool = False
    model_armor_project: str = ""
    model_armor_location: str = "us-central1"
    model_armor_template_id: str = ""
    citizen_max_tool_calls_per_turn: int = 10
    citizen_max_loop_iterations: int = 2
    citizen_recent_message_window: int = 6
    # Counter verification code used instead of a random one while no SMS gateway exists.
    # Honoured only when app_env is "development"; production always sends a random code.
    assisted_demo_otp: str = "000000"
    officer_max_tool_calls_per_turn: int = 8
    officer_max_loop_iterations: int = 2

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

    def production_problems(self, service: str | None = None) -> list[str]:
        """What stops this service running in production. Without a service, checks them all."""
        problems = []
        if self.auth_provider != "wso2":
            problems.append("AUTH_PROVIDER must be wso2")
        needed = SERVICE_SECRETS.get(service or "", sorted(set().union(*SERVICE_SECRETS.values())))
        for name in ("pii_hash_key", *needed):
            value = getattr(self, name)
            default = type(self).model_fields[name].default
            if not value or value == default or value.startswith("change-me"):
                problems.append(f"{name.upper()} must be set to a secret value")
        if not self.gov_signing_key:
            problems.append("GOV_SIGNING_KEY must be set")
        return problems

    def model_provider(self, role: ModelRole) -> str:
        explicit = getattr(self, f"{role.lower()}_model_provider")
        if explicit is not None:
            return str(explicit)
        return "vllm" if self.ai_stack == "self_hosted" else "gemini"

    def model_name(self, role: ModelRole) -> str:
        return getattr(self, f"{role.lower()}_model")

    def model_url(self, role: ModelRole) -> str:
        explicit = str(getattr(self, f"{role.lower()}_model_url"))
        if explicit:
            return explicit
        return self.vllm_base_url if self.model_provider(role) == "vllm" else ""

    def resolved_tts_provider(self) -> Literal["espeak", "google"]:
        if self.tts_provider != "auto":
            return self.tts_provider
        return "espeak" if self.ai_stack == "self_hosted" else "google"


@lru_cache
def get_settings() -> Settings:
    return Settings()
