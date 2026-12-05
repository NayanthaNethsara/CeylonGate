import pytest
from cg_common.config import Settings
from cg_common.web import create_service_app


def test_development_defaults_are_not_production_ready() -> None:
    problems = Settings(
        _env_file=None, auth_provider="local", internal_service_token="local-internal-token"
    ).production_problems()
    assert "AUTH_PROVIDER must be wso2" in problems
    assert "INTERNAL_SERVICE_TOKEN must be set to a secret value" in problems
    assert "GOV_SIGNING_KEY must be set" in problems


def test_hardened_settings_pass_production_checks() -> None:
    settings = Settings(
        _env_file=None,
        app_env="production",
        auth_provider="wso2",
        internal_service_token="s3cret-internal",
        pii_hash_key="s3cret-pii",
        gov_signing_key="/run/secrets/gov-signing-key.pem",
        staff_mfa_required=True,
    )
    assert settings.production_problems() == []


def test_service_refuses_to_start_in_production_with_unsafe_settings(monkeypatch) -> None:
    unsafe = Settings(_env_file=None, app_env="production", auth_provider="local")
    monkeypatch.setattr("cg_common.web.get_settings", lambda: unsafe)
    with pytest.raises(RuntimeError, match="refuses to start"):
        create_service_app("gateway")
