# Clinical QA System

## Quick Commands
```bash
# Run server (dev)
uvicorn app.main:app --reload --port 8000

# Run tests
pytest -xvs

# Run single test file
pytest tests/test_adapters.py -xvs

# Run migrations
alembic upgrade head

# Create new migration
alembic revision --autogenerate -m "description"

# Docker
docker compose up --build
```

## Architecture
FastAPI backend answering clinical/medical questions with cited sources from ClinicalTrials.gov API v2 and PubMed E-utilities.

**LLM:** Vertex AI Gemini (`gemini-2.5-flash`) — free tier via Google Cloud service account

**Pipeline:** Question → Query Understanding (Gemini) → Query Router → Fan-out to Adapters (asyncio.gather) → Aggregator (dedup/rank) → Answer Synthesis (Gemini) → Response with citations

## Key Patterns
- **Shared httpx.AsyncClient** created in FastAPI lifespan, stored on `app.state.http_client`, passed to adapters
- **Gemini model** on `app.state.gemini_model` — `vertexai.generative_models.GenerativeModel` instance
- **DB sessions** via `get_db` FastAPI dependency (SQLAlchemy async)
- **Adapters** accept `httpx.AsyncClient` in constructor — no global state, fully testable
- **Rate limiting** via async token bucket in `app/utils/rate_limiter.py`
- **Caching** via TTLCache in `app/utils/cache.py` (query_cache 24h, source_cache 7d)
- **Prompts** are plain Python strings in `app/prompts/` — no Jinja
- **JSON mode** enforced via `response_mime_type="application/json"` in Gemini calls

## Project Layout
```
app/
├── main.py              # FastAPI app, CORS, lifespan, Vertex AI init
├── config.py            # Settings via pydantic-settings
├── models/
│   ├── schemas.py       # Pydantic request/response models
│   └── database.py      # SQLAlchemy async engine, session, ORM models
├── routers/
│   └── questions.py     # API endpoints (POST /ask, GET /ask/{id}, GET /sources/{id}, GET /health)
├── services/
│   ├── query_understanding.py  # Gemini → ParsedQuery
│   ├── query_router.py         # Decides which adapters to query
│   ├── answer_synthesis.py     # Gemini → cited answer
│   └── aggregator.py           # Orchestrator: dedup, rank, build citations
├── adapters/
│   ├── base.py                 # Abstract base adapter
│   ├── clinical_trials.py      # ClinicalTrials.gov v2 (JSON)
│   └── pubmed.py               # PubMed ESearch + EFetch (JSON + XML/lxml)
├── utils/
│   ├── rate_limiter.py         # Async token bucket
│   ├── cache.py                # TTLCache wrapper
│   └── mesh_mapper.py          # Medical term → MeSH term mapping
└── prompts/
    ├── query_parse.py          # Query understanding prompt
    └── synthesis.py            # Answer synthesis prompt
```

## API Endpoints
- `POST /api/v1/ask` — Submit a clinical question, get cited answer
- `GET /api/v1/ask/{question_id}` — Retrieve stored answer by ID
- `GET /api/v1/sources/{question_id}` — Full source details for a question
- `GET /api/v1/health` — App + external API connectivity status

## External APIs
- **ClinicalTrials.gov v2**: `https://clinicaltrials.gov/api/v2/studies` — JSON, no auth, rate limit 50 req/min
- **PubMed E-utilities**: ESearch (JSON) + EFetch (XML) — optional API key raises limit from 3/s to 10/s
- **Vertex AI Gemini**: `gemini-2.5-flash` — auth via GCP service account JSON

## Environment Variables (see .env.example)
- `GOOGLE_APPLICATION_CREDENTIALS` (path to GCP service account JSON)
- `VERTEX_PROJECT` (GCP project ID)
- `VERTEX_LOCATION` (default: us-central1)
- `GEMINI_MODEL` (default: gemini-2.5-flash)
- `DATABASE_URL` (required, postgresql+asyncpg://...)
- `NCBI_API_KEY` (optional, for higher PubMed rate limits)
- `LOG_LEVEL` (default: INFO)
- `CORS_ORIGINS` (default: ["*"])

## Testing
- `pytest-asyncio` with mode=auto
- `pytest-httpx` for mocking external HTTP calls
- `aiosqlite` + SQLite in-memory for DB tests
- Gemini model mocked via `MagicMock` with `generate_content_async`
- **Never call real external APIs in tests**
- UUID PKs stored as String for SQLite compatibility

## DB Models
- `Question`: id (uuid), text, parsed_query (JSON), status (PENDING→PROCESSING→COMPLETED|FAILED), created_at
- `Answer`: id (uuid), question_id FK, content, confidence, created_at
- `Source`: id (uuid), answer_id FK, source_type, external_id, title, url, snippet, metadata (JSON)
