import os
from collections.abc import AsyncIterator

import pytest

from tests.pg_test_db import TEST_CACHE_URL, TEST_DATABASE_URL

os.environ["AUTH_PROVIDER"] = "local"
os.environ["DATABASE_URL"] = TEST_DATABASE_URL
os.environ["CACHE_URL"] = TEST_CACHE_URL
os.environ["INTERNAL_TOKEN_PORTAL"] = "test-portal-token"
os.environ["INTERNAL_TOKEN_GATEWAY"] = "test-gateway-token"
os.environ["INTERNAL_TOKEN_SOVEREIGN"] = "test-sovereign-token"
os.environ["PII_HASH_KEY"] = "test-pii-key"
os.environ["GOOGLE_API_KEY"] = ""
os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = ""
os.environ["LOCAL_JWT_SECRET"] = "test-local-jwt-secret-0123456789abcdef"
os.environ["HOTEL_CLIENT_ID"] = "cl_cinnamon_concierge_01"
os.environ["HOTEL_AGENT_ID"] = ""
os.environ["HOTEL_AUTH_PROVIDER"] = "local"
os.environ["HOTEL_CLIENT_SECRET"] = "cinnamon-dev-secret"
os.environ["HOTEL_AGENT_SECRET"] = ""
os.environ["HOTEL_WEB_CLIENT_ID"] = "cinnamon-web"
os.environ["HOTEL_LOCAL_JWT_SECRET"] = os.environ["LOCAL_JWT_SECRET"]
os.environ["HOTEL_GOOGLE_API_KEY"] = ""
os.environ["HOTEL_UBER_URL"] = ""
os.environ["RIDE_AUTH_PROVIDER"] = "local"
os.environ["RIDE_CLIENT_ID"] = "cl_uber_rides_01"
os.environ["RIDE_CLIENT_SECRET"] = "uber-dev-secret"
os.environ["RIDE_WEB_CLIENT_ID"] = "uber-web"
os.environ["RIDE_LOCAL_JWT_SECRET"] = os.environ["LOCAL_JWT_SECRET"]
os.environ["RIDE_GOOGLE_API_KEY"] = ""
os.environ["RIDE_WATCH_EVENTS"] = "false"
os.environ["WSO2_CEYLONGATE_CLIENT_ID"] = "ceylongate-web"
os.environ["WSO2_STAFF_CLIENT_ID"] = ""
os.environ["STAFF_MFA_REQUIRED"] = "true"
os.environ["WSO2_CINNAMON_CLIENT_ID"] = "cinnamon-web"
os.environ["WSO2_MCP_RESOURCE"] = "http://localhost:8000/mcp"
os.environ["WSO2_MCP_AUDIENCE_CHECK"] = "false"
os.environ["PUBLIC_GATEWAY_URL"] = "http://localhost:8000"
os.environ["GOV_WEB_URL"] = "http://localhost:3000"
os.environ["HOTEL_AGENT_URL"] = "http://localhost:8100"

from tests.system import Gateway, build_system  # noqa: E402


@pytest.fixture
async def gateway(monkeypatch) -> AsyncIterator[Gateway]:
    async for system in build_system(monkeypatch):
        yield system
