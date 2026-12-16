"""FastAPI application entrypoint with CORS and automatic DB initialization."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import api_router
from app.core.config import settings
from app.db.seed import ensure_seeded


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Ensure schema creation and idempotent seed data on startup."""
    ensure_seeded()
    yield


app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    description="Multi-role local employment marketplace API (Worker, Employer, Client, Professional).",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    """Liveness check endpoint."""
    return {"status": "ok", "app": settings.app_name}


app.include_router(api_router, prefix=settings.api_v1_prefix)
