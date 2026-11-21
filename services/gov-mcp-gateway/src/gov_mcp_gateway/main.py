from fastapi import FastAPI

app = FastAPI(title="CeylonGate Gov MCP Gateway")


@app.get("/health")
async def read_health() -> dict[str, str]:
    return {"status": "ok", "service": "gov-mcp-gateway"}
