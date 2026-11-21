from typing import Annotated

from ceylongate_core import ActorContext
from fastapi import Depends, FastAPI

from agents_gov.auth import require_auth

app = FastAPI(title="CeylonGate Sovereign Gov Agents")


@app.get("/health")
async def read_health() -> dict[str, str]:
    return {"status": "ok", "service": "agents-gov"}


@app.get("/api/auth/whoami", response_model=ActorContext)
async def read_whoami(actor: Annotated[ActorContext, Depends(require_auth())]) -> ActorContext:
    return actor
