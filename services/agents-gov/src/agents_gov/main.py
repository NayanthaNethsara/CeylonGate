from fastapi import FastAPI

app = FastAPI(title="CeylonGate Sovereign Gov Agents")


@app.get("/health")
async def read_health() -> dict[str, str]:
    return {"status": "ok", "service": "agents-gov"}
