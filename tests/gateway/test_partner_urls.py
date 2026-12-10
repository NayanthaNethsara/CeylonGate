import pytest
from cg_common.config import get_settings
from cg_common.errors import CGError
from cg_gateway.services.partner_urls import check_partner_url


@pytest.fixture
def production(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "app_env", "production")


@pytest.mark.parametrize(
    "url",
    [
        "http://8.8.8.8/webhook",
        "https://127.0.0.1/webhook",
        "https://10.0.0.5/webhook",
        "https://169.254.169.254/latest/meta-data",
        "https://172.28.0.3:8000/internal/audit",
        "https://[::1]/webhook",
        "ftp://8.8.8.8/webhook",
        "not a url",
    ],
)
async def test_production_refuses_non_public_partner_urls(production: None, url: str) -> None:
    with pytest.raises(CGError) as error:
        await check_partner_url(url)
    assert error.value.code == "VALIDATION_ERROR"


async def test_production_accepts_a_public_https_url(production: None) -> None:
    await check_partner_url("https://8.8.8.8/webhook")


async def test_development_allows_local_partner_urls() -> None:
    await check_partner_url("http://localhost:8100/webhooks/ceylongate")


async def test_webhook_to_a_private_address_is_not_sent(production: None) -> None:
    from cg_gateway.services.webhooks import _send_signed

    status, error = await _send_signed("https://10.0.0.5/webhook", "task.updated", {})
    assert status is None
    assert error == "Partner URLs must reach a public address"
