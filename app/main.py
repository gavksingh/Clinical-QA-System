"""FastAPI application entry point."""

import logging
import os
from contextlib import asynccontextmanager

import httpx
import vertexai
from vertexai.generative_models import GenerativeModel
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.routers.questions import router as questions_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manage application lifecycle: create shared clients on startup, close on shutdown."""
    settings = get_settings()

    # Configure logging
    logging.basicConfig(level=getattr(logging, settings.log_level.upper(), logging.INFO))

    # Set Google credentials path if provided (local dev only; Cloud Run uses ADC)
    if settings.google_application_credentials:
        os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = settings.google_application_credentials

    # Initialize Vertex AI
    vertexai.init(project=settings.vertex_project, location=settings.vertex_location)

    # Create shared HTTP client
    app.state.http_client = httpx.AsyncClient(
        timeout=httpx.Timeout(settings.external_api_timeout),
        follow_redirects=True,
    )

    # Create Gemini model instance
    app.state.gemini_model = GenerativeModel(settings.gemini_model)

    # Auto-create tables for SQLite (Cloud Run demo; Postgres uses Alembic)
    if "sqlite" in settings.database_url:
        from app.models.database import Base, get_engine
        engine = get_engine(settings.database_url)
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        await engine.dispose()

    logger.info("Application started (Gemini model: %s)", settings.gemini_model)
    yield

    # Cleanup
    await app.state.http_client.aclose()
    logger.info("Application shut down")


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    app = FastAPI(
        title="Clinical QA System",
        description=(
            "Ask clinical and medical questions and get accurate, "
            "cited answers sourced from ClinicalTrials.gov and PubMed."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Routers
    app.include_router(questions_router)

    return app


app = create_app()
