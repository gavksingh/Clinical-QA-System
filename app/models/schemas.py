"""Pydantic request/response models."""

from datetime import datetime

from pydantic import BaseModel, Field


# --- Request Models ---

class QuestionFilters(BaseModel):
    """Optional filters for narrowing search results."""
    date_range: str | None = Field(None, description="last_year, last_2_years, last_5_years")
    study_status: list[str] | None = Field(None, description="e.g. ['RECRUITING', 'COMPLETED']")
    source_preference: str | None = Field(None, description="both, clinicaltrials, pubmed")


class QuestionRequest(BaseModel):
    """Request body for POST /api/v1/ask."""
    question: str = Field(..., min_length=5, max_length=1000, description="Clinical question")
    filters: QuestionFilters | None = None

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "question": "What are the latest clinical trials for metformin in type 2 diabetes?",
                    "filters": {"date_range": "last_2_years", "source_preference": "both"},
                }
            ]
        }
    }


# --- Internal Models ---

class ParsedQuery(BaseModel):
    """Structured query extracted by LLM from natural language question."""
    condition: str | None = None
    intervention: str | None = None
    study_phase: str | None = None
    date_range: str | None = None
    intent: str = Field(
        default="general",
        description="trial_discovery | evidence_review | safety_info | general",
    )
    mesh_terms: list[str] = Field(default_factory=list)
    original_question: str = ""


class SourceResult(BaseModel):
    """A single result from an external data source."""
    source_type: str  # clinicaltrials | pubmed
    external_id: str  # NCT ID or PMID
    title: str
    url: str
    snippet: str = ""
    metadata: dict = Field(default_factory=dict)


# --- Response Models ---

class Citation(BaseModel):
    """A citation in the response."""
    id: int
    source: str  # clinicaltrials | pubmed
    title: str
    identifier: str  # NCT ID or PMID
    url: str
    snippet: str


class ResponseMetadata(BaseModel):
    """Metadata about the response."""
    sources_queried: list[str]
    total_sources_found: int
    processing_time_ms: int


class QuestionResponse(BaseModel):
    """Response for POST /api/v1/ask and GET /api/v1/ask/{id}."""
    question_id: str
    answer: str
    confidence: str = Field(description="high | medium | low")
    citations: list[Citation]
    metadata: ResponseMetadata


class SourceDetailResponse(BaseModel):
    """Full source details for GET /api/v1/sources/{question_id}."""
    question_id: str
    sources: list[Citation]


class HealthResponse(BaseModel):
    """Response for GET /api/v1/health."""
    status: str
    database: str
    clinicaltrials_api: str
    pubmed_api: str


class ErrorResponse(BaseModel):
    """Structured error response."""
    detail: str
    error_type: str | None = None
