from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    gov_mcp_gateway_port: int = 8000
    agents_gov_port: int = 8001
    agent_b2b_port: int = 8002

    gov_mcp_gateway_url: str = "http://localhost:8000"
    agents_gov_url: str = "http://localhost:8001"
    agent_b2b_url: str = "http://localhost:8002"
    cors_origins: str = "http://localhost:3000,http://localhost:3001"

    database_url: str = ""
    gov_database_url: str = ""
    b2b_database_url: str = ""

    gov_llm_provider: str = "gemini"
    gov_llm_model: str = "gemini-2.5-flash"
    gov_llm_api_base: str = ""
    gov_llm_api_key: str = ""

    b2b_llm_provider: str = "gemini"
    b2b_llm_model: str = "gemini-2.5-flash"
    b2b_llm_api_base: str = ""
    b2b_llm_api_key: str = ""
    google_api_key: str = ""

    wso2_base_url: str = ""
    wso2_issuer: str = ""
    wso2_jwks_url: str = ""
    wso2_public_audience: str = "gov-mcp-public"
    wso2_internal_audience: str = "gov-mcp-internal"
    wso2_cinnamon_client_id: str = ""
    wso2_b2b_client_ids: str = ""
    wso2_gov_immigration_agent_id: str = ""
    wso2_gov_immigration_agent_secret: str = ""
    wso2_jwks_cache_ttl_seconds: int = 300
    wso2_allowed_algorithms: tuple[str, ...] = ("RS256",)

    @property
    def resolved_b2b_client_ids(self) -> frozenset[str]:
        ids = {item.strip() for item in self.wso2_b2b_client_ids.split(",") if item.strip()}
        if self.wso2_cinnamon_client_id.strip():
            ids.add(self.wso2_cinnamon_client_id.strip())
        return frozenset(ids)

    @property
    def resolved_cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def resolved_gov_database_url(self) -> str:
        return self.database_url or self.gov_database_url or "sqlite+aiosqlite:///./gov_sandbox.db"

    @property
    def resolved_b2b_database_url(self) -> str:
        return self.database_url or self.b2b_database_url or "sqlite+aiosqlite:///./b2b_sandbox.db"

    @property
    def resolved_wso2_jwks_url(self) -> str:
        if self.wso2_jwks_url:
            return self.wso2_jwks_url
        if self.wso2_base_url:
            return f"{self.wso2_base_url.rstrip('/')}/oauth2/jwks"
        return ""

    @property
    def resolved_wso2_issuer(self) -> str:
        if self.wso2_issuer:
            return self.wso2_issuer
        if self.wso2_base_url:
            return f"{self.wso2_base_url.rstrip('/')}/oauth2/token"
        return ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
