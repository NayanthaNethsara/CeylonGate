import hmac
from datetime import UTC, datetime
from typing import Annotated

from cg_common.auth import issue_local_token, verify_token
from cg_common.config import get_settings
from cg_common.errors import CGError
from fastapi import APIRouter, Form
from pydantic import BaseModel

from cg_gateway.crypto import secret_hash
from cg_gateway.db import Session
from cg_gateway.models import PartnerCredential
from cg_gateway.repositories import PartnerRepository

router = APIRouter(prefix="/local/oauth2", tags=["local auth"])

TOKEN_EXCHANGE = "urn:ietf:params:oauth:grant-type:token-exchange"
TOKEN_LIFETIME = 600


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "Bearer"
    expires_in: int = TOKEN_LIFETIME
    scope: str


def _aware(moment: datetime) -> datetime:
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def _secret_ok(key: PartnerCredential, secret: str) -> bool:
    candidate = secret_hash(secret)
    if key.secret_hash and hmac.compare_digest(candidate, key.secret_hash):
        return True
    return bool(
        key.previous_secret_hash
        and key.previous_valid_until
        and _aware(key.previous_valid_until) > datetime.now(UTC)
        and hmac.compare_digest(candidate, key.previous_secret_hash)
    )


def _scopes(available: list[str], requested: str | None) -> list[str]:
    if not requested:
        return sorted(available)
    return sorted(set(available) & set(requested.split()))


@router.post("/token", response_model=TokenOut)
async def token(
    session: Session,
    grant_type: Annotated[str, Form()],
    client_id: Annotated[str | None, Form()] = None,
    client_secret: Annotated[str | None, Form()] = None,
    scope: Annotated[str | None, Form()] = None,
    subject_token: Annotated[str | None, Form()] = None,
    actor_token: Annotated[str | None, Form()] = None,
) -> TokenOut:
    if get_settings().auth_provider != "local":
        raise CGError("NOT_FOUND", "Local tokens are only issued with AUTH_PROVIDER=local")
    if grant_type == "client_credentials":
        key = (
            await PartnerRepository(session).get_credential_by_client_id(client_id)
            if client_id
            else None
        )
        if key is None or not client_secret or not _secret_ok(key, client_secret):
            raise CGError("UNAUTHENTICATED", "Invalid client credentials")
        if key.revoked_at is not None or _aware(key.expires_at) <= datetime.now(UTC):
            raise CGError("KEY_REVOKED", "This agent key is revoked or expired")
        scopes = _scopes(key.scopes, scope)
        access = issue_local_token(
            key.client_id,
            scopes,
            TOKEN_LIFETIME,
            client_id=key.client_id,
            aud=get_settings().wso2_mcp_resource,
            cg_partner_id=key.partner_id,
        )
        return TokenOut(access_token=access, scope=" ".join(scopes))
    if grant_type == TOKEN_EXCHANGE:
        if not subject_token or not actor_token:
            raise CGError("VALIDATION_ERROR", "subject_token and actor_token are required")
        user = await verify_token(subject_token)
        agent = await verify_token(actor_token)
        if user.kind != "user" or agent.kind != "partner_agent":
            raise CGError("UNAUTHENTICATED", "Exchange a guest token for an agent token")
        settings = get_settings()
        user.require_app(settings.wso2_cinnamon_client_id, settings.wso2_ceylongate_client_id)
        scopes = _scopes(sorted(agent.scopes), scope)
        claims = {
            "act": {"sub": agent.agent_client_id},
            "azp": agent.agent_client_id,
            "aud": settings.wso2_mcp_resource,
            "cg_partner_id": agent.partner_id,
        }
        if user.email:
            claims["email"] = user.email
        access = issue_local_token(user.subject, scopes, TOKEN_LIFETIME, **claims)
        return TokenOut(access_token=access, scope=" ".join(scopes))
    raise CGError("VALIDATION_ERROR", f"Unsupported grant_type {grant_type}")
