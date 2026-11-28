import os
from collections.abc import AsyncIterator

import pytest

os.environ.setdefault("AUTH_PROVIDER", "local")
os.environ["AUTH_PROVIDER"] = "local"
os.environ["INTERNAL_SERVICE_TOKEN"] = "test-internal-token"
os.environ["PII_HASH_KEY"] = "test-pii-key"
os.environ["CACHE_URL"] = ""
os.environ["GOOGLE_API_KEY"] = ""
os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = ""
os.environ["HOTEL_CLIENT_ID"] = "cl_cinnamon_concierge_01"
os.environ["HOTEL_CLIENT_SECRET"] = "cinnamon-dev-secret"
os.environ["HOTEL_AGENT_ID"] = ""
os.environ["HOTEL_AGENT_SECRET"] = ""

from tests.system import INTERNAL_HEADERS, Gateway, build_system  # noqa: E402


@pytest.fixture
async def gateway(tmp_path, monkeypatch) -> AsyncIterator[Gateway]:
    async for system in build_system(tmp_path, monkeypatch):
        yield system


__all__ = ["INTERNAL_HEADERS"]
