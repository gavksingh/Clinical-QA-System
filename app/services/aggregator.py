"""Orchestrator: deduplicates, ranks, builds citations, and runs the full pipeline."""

import asyncio
import logging
import time
from difflib import SequenceMatcher

import httpx
from sqlalchemy.ext.asyncio import AsyncSession
from vertexai.generative_models import GenerativeModel

from app.adapters.clinical_trials import ClinicalTrialsAdapter
from app.adapters.pubmed import PubMedAdapter
from app.models.database import Answer, Question, QuestionStatus, Source, SourceType
from app.models.schemas import (
    Citation,
    ParsedQuery,
    QuestionResponse,
    ResponseMetadata,
    SourceResult,
)
from app.services.answer_synthesis import synthesize_answer
from app.services.query_router import route_query
from app.services.query_understanding import parse_query

logger = logging.getLogger(__name__)


def _title_similarity(a: str, b: str) -> float:
    """Compute title similarity ratio (0.0 to 1.0)."""
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def deduplicate_sources(sources: list[SourceResult]) -> list[SourceResult]:
    """Remove duplicate sources by external ID or high title similarity (>85%)."""
    seen_ids: set[str] = set()
    unique: list[SourceResult] = []

    for source in sources:
        # Skip exact ID duplicates
        if source.external_id in seen_ids:
            continue

        # Check title similarity against existing results
        is_dup = False
        for existing in unique:
            if _title_similarity(source.title, existing.title) > 0.85:
                is_dup = True
                break

        if not is_dup:
            seen_ids.add(source.external_id)
            unique.append(source)

    return unique


def rank_sources(sources: list[SourceResult]) -> list[SourceResult]:
    """Rank sources by: recency (40%), relevance (30%), quality (20%), source type (10%).

    Since we don't have true relevance scores from the APIs, we use a heuristic approach.
    """

    def score(source: SourceResult) -> float:
        s = 0.0
        meta = source.metadata

        # Recency (40%): prefer recent studies
        date_str = meta.get("start_date", "") or meta.get("publication_date", "")
        if date_str:
            try:
                year = int(date_str[:4])
                # Normalize: 2024=1.0, 2020=0.5, 2015=0.0
                s += 0.4 * min(1.0, max(0.0, (year - 2015) / 9))
            except (ValueError, IndexError):
                s += 0.2  # Unknown date gets middle score

        # Relevance (30%): longer snippets suggest more relevant content
        snippet_len = len(source.snippet)
        s += 0.3 * min(1.0, snippet_len / 500)

        # Quality (20%): Phase 3/4 trials and larger enrollment score higher
        phases = meta.get("phases", [])
        if any("PHASE3" in str(p).upper().replace(" ", "") for p in phases):
            s += 0.15
        elif any("PHASE4" in str(p).upper().replace(" ", "") for p in phases):
            s += 0.20
        elif any("PHASE2" in str(p).upper().replace(" ", "") for p in phases):
            s += 0.10

        enrollment = meta.get("enrollment")
        if enrollment and isinstance(enrollment, int) and enrollment > 100:
            s += 0.05

        # Source type (10%): slight preference for peer-reviewed literature
        if source.source_type == "pubmed":
            s += 0.10
        else:
            s += 0.05

        return s

    return sorted(sources, key=score, reverse=True)


def build_citations(sources: list[SourceResult]) -> list[Citation]:
    """Convert ranked SourceResults into Citation objects with sequential IDs."""
    return [
        Citation(
            id=i + 1,
            source=source.source_type,
            title=source.title,
            identifier=source.external_id,
            url=source.url,
            snippet=source.snippet[:300],
        )
        for i, source in enumerate(sources)
    ]


async def process_question(
    question_text: str,
    filters: dict | None,
    db: AsyncSession,
    http_client: httpx.AsyncClient,
    gemini_model: GenerativeModel,
) -> QuestionResponse:
    """Full pipeline: parse → route → fetch → aggregate → synthesize → persist."""
    start_time = time.monotonic()

    # Create question record
    question = Question(text=question_text, status=QuestionStatus.PROCESSING)
    db.add(question)
    await db.flush()
    question_id = question.id

    try:
        # Step 1: Parse query
        parsed_query = await parse_query(question_text, gemini_model)
        question.parsed_query = parsed_query.model_dump()

        # Step 2: Route to sources
        source_pref = filters.get("source_preference") if filters else None
        sources_to_query = route_query(parsed_query, source_pref)

        # Step 3: Fan out to adapters concurrently
        all_sources = await _fetch_from_adapters(
            parsed_query, sources_to_query, http_client
        )

        # Step 4: Deduplicate and rank
        unique_sources = deduplicate_sources(all_sources)
        ranked_sources = rank_sources(unique_sources)

        # Limit to top 20 for synthesis
        top_sources = ranked_sources[:20]

        # Step 5: Synthesize answer
        answer_text, confidence = await synthesize_answer(
            question_text, top_sources, gemini_model
        )

        # Step 6: Build citations
        citations = build_citations(top_sources)

        # Step 7: Persist to database
        answer = Answer(
            question_id=question_id,
            content=answer_text,
            confidence=confidence,
        )
        db.add(answer)
        await db.flush()

        for citation in citations:
            source_record = Source(
                answer_id=answer.id,
                source_type=SourceType(citation.source),
                external_id=citation.identifier,
                title=citation.title,
                url=citation.url,
                snippet=citation.snippet,
            )
            db.add(source_record)

        question.status = QuestionStatus.COMPLETED
        await db.commit()

        elapsed_ms = int((time.monotonic() - start_time) * 1000)

        return QuestionResponse(
            question_id=question_id,
            answer=answer_text,
            confidence=confidence,
            citations=citations,
            metadata=ResponseMetadata(
                sources_queried=sources_to_query,
                total_sources_found=len(all_sources),
                processing_time_ms=elapsed_ms,
            ),
        )

    except Exception as exc:
        logger.error("Pipeline failed for question %s: %s", question_id, exc)
        question.status = QuestionStatus.FAILED
        await db.commit()
        raise


async def _fetch_from_adapters(
    parsed_query: ParsedQuery,
    sources_to_query: list[str],
    http_client: httpx.AsyncClient,
) -> list[SourceResult]:
    """Fetch results from selected adapters concurrently."""
    adapters = {
        "clinicaltrials": ClinicalTrialsAdapter(http_client),
        "pubmed": PubMedAdapter(http_client),
    }

    tasks = []
    for source_name in sources_to_query:
        adapter = adapters.get(source_name)
        if adapter:
            tasks.append(_safe_adapter_search(adapter, parsed_query))

    results = await asyncio.gather(*tasks)
    # Flatten list of lists
    all_sources: list[SourceResult] = []
    for result_list in results:
        all_sources.extend(result_list)

    return all_sources


async def _safe_adapter_search(adapter, parsed_query: ParsedQuery) -> list[SourceResult]:
    """Wrapper that catches adapter errors and returns empty list on failure."""
    try:
        return await adapter.search(parsed_query)
    except Exception as exc:
        logger.error("Adapter %s failed: %s", adapter.source_name, exc)
        return []
