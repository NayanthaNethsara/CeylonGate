import os

os.environ.setdefault("AUTH_PROVIDER", "local")
os.environ["INTERNAL_SERVICE_TOKEN"] = "test-internal-token"
os.environ["PII_HASH_KEY"] = "test-pii-key"
os.environ["CACHE_URL"] = ""
os.environ["GOOGLE_API_KEY"] = ""
os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = ""

INTERNAL_HEADERS = {"X-Internal-Token": "test-internal-token"}
