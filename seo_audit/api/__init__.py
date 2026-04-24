"""FastAPI app factory."""

from __future__ import annotations

from fastapi import FastAPI

from .routes import router


def create_app() -> FastAPI:
    app = FastAPI(
        title="seo-audit",
        version="0.1.0",
        description="Audit programmatic-SEO sites for quality issues.",
    )
    app.include_router(router)
    return app
