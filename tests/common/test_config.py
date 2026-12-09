import pytest
from cg_common.config import Settings
from cg_common.web import create_service_app


def test_development_defaults_are_not_production_ready() -> None:
    problems = Settings(
        _env_file=None,
        auth_provider="local",
        internal_token_portal="local-portal-token",
        internal_token_gateway="local-gateway-token",
    ).production_problems("gov-portal-api")
    assert "AUTH_PROVIDER must be wso2" in problems
    assert "INTERNAL_TOKEN_PORTAL must be set to a secret value" in problems
    assert "INTERNAL_TOKEN_GATEWAY must be set to a secret value" in problems
    assert "PORTAL_IDENTITY_KEY must be set to a secret value" in problems
    assert "GOV_SIGNING_KEY must be set" in problems


def test_each_service_needs_only_its_own_internal_secrets() -> None:
    settings = Settings(_env_file=None, portal_identity_key="", portal_identity_public_key="")
    sandboxes = settings.production_problems("sandboxes")
    gateway = settings.production_problems("gateway")
    assert not any("PORTAL_IDENTITY" in problem for problem in sandboxes)
    assert "PORTAL_IDENTITY_PUBLIC_KEY must be set to a secret value" in gateway
    assert "PORTAL_IDENTITY_KEY must be set to a secret value" not in gateway


def test_hardened_settings_pass_production_checks() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        auth_provider="wso2",
        internal_token_portal="s3cret-portal",
        internal_token_gateway="s3cret-gateway",
        internal_token_sovereign="s3cret-sovereign",
        portal_identity_key="/run/secrets/portal-identity-key.pem",
        portal_identity_public_key="/run/secrets/portal-identity-public-key.pem",
        pii_hash_key="s3cret-pii",
        gov_signing_key="/run/secrets/gov-signing-key.pem",
        staff_mfa_required=True,
    )
    assert settings.production_problems() == []


def test_production_allows_opting_out_of_staff_mfa() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        auth_provider="wso2",
        internal_token_portal="s3cret-portal",
        internal_token_gateway="s3cret-gateway",
        internal_token_sovereign="s3cret-sovereign",
        portal_identity_key="/run/secrets/portal-identity-key.pem",
        portal_identity_public_key="/run/secrets/portal-identity-public-key.pem",
        pii_hash_key="s3cret-pii",
        gov_signing_key="/run/secrets/gov-signing-key.pem",
        staff_mfa_required=False,
    )
    assert settings.production_problems() == []


def test_service_refuses_to_start_in_production_with_unsafe_settings(monkeypatch) -> None:
    unsafe = Settings(_env_file=None, app_env="production", auth_provider="local")
    monkeypatch.setattr("cg_common.web.get_settings", lambda: unsafe)
    with pytest.raises(RuntimeError, match="refuses to start"):
        create_service_app("gateway")


def test_production_disables_openapi_docs(monkeypatch) -> None:
    prod = Settings(
        _env_file=None,
        app_env="production",
        auth_provider="wso2",
        internal_token_gateway="s3cret-gateway",
        internal_token_portal="s3cret-portal",
        internal_token_sovereign="s3cret-sovereign",
        portal_identity_public_key="pub",
        pii_hash_key="s3cret-pii",
        gov_signing_key="priv",
        staff_mfa_required=True,
    )
    monkeypatch.setattr("cg_common.web.get_settings", lambda: prod)
    prod_app = create_service_app("gateway")
    assert prod_app.docs_url is None
    assert prod_app.redoc_url is None
    assert prod_app.openapi_url is None

    dev = Settings(_env_file=None, app_env="development")
    monkeypatch.setattr("cg_common.web.get_settings", lambda: dev)
    dev_app = create_service_app("gateway")
    assert dev_app.docs_url == "/docs"
    assert dev_app.openapi_url == "/openapi.json"
