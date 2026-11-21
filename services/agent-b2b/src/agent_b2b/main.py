from fastapi import FastAPI

app = FastAPI(title="CeylonGate B2B Concierge Agent")


@app.get("/health")
async def read_health() -> dict[str, str]:
    return {"status": "ok", "service": "agent-b2b"}
