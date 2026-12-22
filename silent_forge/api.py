from fastapi import FastAPI

app = FastAPI(title="SILENT FORGE AI", version="0.1.0")


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "silent-forge-ai", "mode": "manual-signals-only"}


@app.get("/")
async def root() -> dict[str, str]:
    return {
        "name": "SILENT FORGE AI",
        "status": "foundation",
        "message": "Market feeds and signal validation are not yet enabled.",
    }
