# Clinical QA System

A FastAPI backend that answers clinical and medical questions with accurate, cited answers sourced from **ClinicalTrials.gov API v2** and **PubMed E-utilities**, powered by **Google Gemini** (Vertex AI).

## Live Demo

| Service | URL |
|---------|-----|
| **Frontend (UI)** | [clinical-qa-frontend-ybn6xfzrsa-uc.a.run.app](https://clinical-qa-frontend-ybn6xfzrsa-uc.a.run.app) |
| **Backend API** | [clinical-qa-backend-ybn6xfzrsa-uc.a.run.app](https://clinical-qa-backend-ybn6xfzrsa-uc.a.run.app) |
| **API Docs (Swagger)** | [clinical-qa-backend-ybn6xfzrsa-uc.a.run.app/docs](https://clinical-qa-backend-ybn6xfzrsa-uc.a.run.app/docs) |
| **Health Check** | [clinical-qa-backend-ybn6xfzrsa-uc.a.run.app/api/v1/health](https://clinical-qa-backend-ybn6xfzrsa-uc.a.run.app/api/v1/health) |

> Deployed on **GCP Cloud Run** (us-central1) with Vertex AI Gemini free tier.

## Architecture

```
Question → Query Understanding (Gemini) → Route → Fan-out to APIs → Aggregate → Synthesize (Gemini) → Response
```

1. **Query Understanding** — Gemini parses the natural language question into structured search parameters (condition, intervention, phase, intent)
2. **Query Router** — Decides which sources to query based on intent and user preferences
3. **Adapters** — Fetch results concurrently from ClinicalTrials.gov and PubMed via `asyncio.gather`
4. **Aggregator** — Deduplicates (by ID + title similarity), ranks (recency, relevance, quality), and builds citations
5. **Answer Synthesis** — Gemini generates an evidence-based answer with inline citations

## Setup

### Prerequisites
- Python 3.12+
- PostgreSQL (or use Docker)
- Google Cloud service account with Vertex AI API enabled
- (Optional) NCBI API key for higher PubMed rate limits

### Local Development

```bash
# Clone and enter project
cd clinical-qa-system

# Create virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env: set VERTEX_PROJECT, GOOGLE_APPLICATION_CREDENTIALS, DATABASE_URL

# Run database migrations
alembic upgrade head

# Start server
uvicorn app.main:app --reload --port 8000
```

### Docker

```bash
# Place your service-account.json in the project root
docker compose up --build
```

## API Endpoints

### POST /api/v1/ask
Submit a clinical question and get a cited answer.

```bash
curl -X POST http://localhost:8000/api/v1/ask \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What are the latest clinical trials for metformin in type 2 diabetes?",
    "filters": {
      "date_range": "last_2_years",
      "source_preference": "both"
    }
  }'
```

**Response:**
```json
{
  "question_id": "uuid",
  "answer": "Research suggests that metformin continues to be... [1] [2]",
  "confidence": "high",
  "citations": [
    {
      "id": 1,
      "source": "clinicaltrials",
      "title": "Metformin for Type 2 Diabetes Prevention",
      "identifier": "NCT12345678",
      "url": "https://clinicaltrials.gov/study/NCT12345678",
      "snippet": "..."
    }
  ],
  "metadata": {
    "sources_queried": ["clinicaltrials", "pubmed"],
    "total_sources_found": 15,
    "processing_time_ms": 3200
  }
}
```

### GET /api/v1/ask/{question_id}
Retrieve a previously answered question.

```bash
curl http://localhost:8000/api/v1/ask/{question_id}
```

### GET /api/v1/sources/{question_id}
Get full source details for a question.

```bash
curl http://localhost:8000/api/v1/sources/{question_id}
```

### GET /api/v1/health
Health check with external API connectivity status.

```bash
curl http://localhost:8000/api/v1/health
```

## Testing

```bash
# Run all tests
pytest -xvs

# Run specific test file
pytest tests/test_adapters.py -xvs

# Run with coverage
pytest --cov=app -xvs
```

## API Documentation

Interactive docs available at:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Environment Variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `GOOGLE_APPLICATION_CREDENTIALS` | Yes | — | Path to GCP service account JSON |
| `VERTEX_PROJECT` | Yes | — | Google Cloud project ID |
| `VERTEX_LOCATION` | No | `us-central1` | Vertex AI region |
| `GEMINI_MODEL` | No | `gemini-2.5-flash` | Gemini model name |
| `DATABASE_URL` | Yes | — | PostgreSQL async URL |
| `NCBI_API_KEY` | No | — | PubMed API key (raises rate limit to 10/s) |
| `LOG_LEVEL` | No | `INFO` | Logging level |
| `CORS_ORIGINS` | No | `["*"]` | Allowed CORS origins |
