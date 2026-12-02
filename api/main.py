from fastapi import FastAPI

from api.routers import ambient, ghg, stack

app = FastAPI(
    title="Foundry CEMS and GHG API",
    version="1.0.0",
    description="Read-only API for stack emissions, ambient air and Green House Gas data.",
)

app.include_router(stack.router, prefix="/api/v1/stack", tags=["Stack emissions"])
app.include_router(ambient.router, prefix="/api/v1/ambient", tags=["Ambient air"])
app.include_router(ghg.router, prefix="/api/v1/ghg", tags=["Green House Gas"])


@app.get("/health", tags=["System"])
def health():
    return {"status": "ok"}