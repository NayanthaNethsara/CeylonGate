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

    database_url: str = ""


@lru_cache
def get_settings() -> Settings:
    return Settings()
