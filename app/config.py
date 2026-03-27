"""Application configuration via environment variables."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Vertex AI / Gemini
    google_application_credentials: str | None = None
    vertex_project: str = "project-cf964f7d-d79b-4b69-81c"
    vertex_location: str = "us-central1"
    gemini_model: str = "gemini-2.5-flash"

    # PubMed
    ncbi_api_key: str | None = None

    # Database
    database_url: str = "postgresql+asyncpg://user:pass@localhost:5432/clinical_qa"

    # App
    log_level: str = "INFO"
    cors_origins: list[str] = ["*"]

    # External API base URLs
    clinicaltrials_base_url: str = "https://clinicaltrials.gov/api/v2"
    pubmed_base_url: str = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils"

    # Rate limiting
    clinicaltrials_rpm: int = 50
    pubmed_rps: int = 10  # with API key; 3 without

    # Timeouts
    external_api_timeout: int = 30

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton."""
    return Settings()
