from typing import Annotated

from ceylongate_core import ActorContext
from fastapi import Depends, FastAPI

from gov_mcp_gateway.auth import require_auth

app = FastAPI(title="CeylonGate Gov MCP Gateway")


@app.get("/health")
async def read_health() -> dict[str, str]:
    return {"status": "ok", "service": "gov-mcp-gateway"}


@app.get("/api/auth/whoami", response_model=ActorContext)
async def read_whoami(actor: Annotated[ActorContext, Depends(require_auth())]) -> ActorContext:
    return actor
