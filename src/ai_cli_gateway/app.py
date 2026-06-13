"""
@explanation: EXPLANATION.md
@module: ai_cli_gateway

Standalone FastAPI service (own port) per module_service_split: thin app that
wires CORS, the chat router, and a health check. A startup guard refuses to run
if a file-based token store is misconfigured inside the repo.
"""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import routes, security

SERVICE_NAME = "ai-cli-gateway"
SERVICE_VERSION = "0.1.0"


def _allowed_origins() -> list:
    raw = os.environ.get("AI_CLI_ALLOWED_ORIGINS", "")
    return [origin.strip() for origin in raw.split(",") if origin.strip()]


def create_app() -> FastAPI:
    app = FastAPI(title=SERVICE_NAME, version=SERVICE_VERSION)

    origins = _allowed_origins()
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_methods=["GET", "POST"],
            allow_headers=["Authorization", "Content-Type"],
        )

    app.include_router(routes.router)

    @app.on_event("startup")
    async def _startup() -> None:
        # Fail fast if a file token store would be readable by the agent.
        security.assert_token_store_outside_repo(routes.repo_root())

    @app.get("/health")
    async def health() -> dict:
        return {"service": SERVICE_NAME, "version": SERVICE_VERSION}

    return app


app = create_app()
