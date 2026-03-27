"""API endpoints for clinical question answering."""

import logging

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.database import Answer, Question, QuestionStatus, get_db
from app.models.schemas import (
    Citation,
    ErrorResponse,
    HealthResponse,
    QuestionRequest,
    QuestionResponse,
    ResponseMetadata,
    SourceDetailResponse,
)
from app.services.aggregator import process_question

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["questions"])


@router.post(
    "/ask",
    response_model=QuestionResponse,
    status_code=201,
    responses={500: {"model": ErrorResponse}},
    summary="Ask a clinical question",
    description="Submit a clinical/medical question and get an evidence-based answer with citations.",
)
async def ask_question(
    body: QuestionRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Process a clinical question through the full pipeline."""
    http_client: httpx.AsyncClient = request.app.state.http_client
    gemini_model = request.app.state.gemini_model

    filters = body.filters.model_dump() if body.filters else None

    try:
        result = await process_question(
            question_text=body.question,
            filters=filters,
            db=db,
            http_client=http_client,
            gemini_model=gemini_model,
        )
        return result
    except Exception as exc:
        logger.error("Failed to process question: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@router.get(
    "/ask/{question_id}",
    response_model=QuestionResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Retrieve a stored answer",
)
async def get_answer(
    question_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Retrieve a previously answered question by ID."""
    stmt = (
        select(Question)
        .where(Question.id == question_id)
        .options(selectinload(Question.answer).selectinload(Answer.sources))
    )
    result = await db.execute(stmt)
    question = result.scalar_one_or_none()

    if question is None:
        raise HTTPException(status_code=404, detail="Question not found")

    if question.status != QuestionStatus.COMPLETED or question.answer is None:
        raise HTTPException(
            status_code=404,
            detail=f"Question status: {question.status.value}. Answer not available.",
        )

    answer = question.answer
    citations = [
        Citation(
            id=i + 1,
            source=s.source_type.value,
            title=s.title,
            identifier=s.external_id,
            url=s.url,
            snippet=s.snippet,
        )
        for i, s in enumerate(answer.sources)
    ]

    return QuestionResponse(
        question_id=question.id,
        answer=answer.content,
        confidence=answer.confidence,
        citations=citations,
        metadata=ResponseMetadata(
            sources_queried=[],
            total_sources_found=len(citations),
            processing_time_ms=0,
        ),
    )


@router.get(
    "/sources/{question_id}",
    response_model=SourceDetailResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Get source details for a question",
)
async def get_sources(
    question_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Return full source details for a previously answered question."""
    stmt = (
        select(Question)
        .where(Question.id == question_id)
        .options(selectinload(Question.answer).selectinload(Answer.sources))
    )
    result = await db.execute(stmt)
    question = result.scalar_one_or_none()

    if question is None or question.answer is None:
        raise HTTPException(status_code=404, detail="Question or answer not found")

    sources = [
        Citation(
            id=i + 1,
            source=s.source_type.value,
            title=s.title,
            identifier=s.external_id,
            url=s.url,
            snippet=s.snippet,
        )
        for i, s in enumerate(question.answer.sources)
    ]

    return SourceDetailResponse(question_id=question_id, sources=sources)


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
)
async def health_check(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Check application health and external API connectivity."""
    # Check database
    db_status = "ok"
    try:
        await db.execute(select(1))
    except Exception:
        db_status = "unavailable"

    # Check ClinicalTrials.gov
    ct_status = "ok"
    try:
        http_client: httpx.AsyncClient = request.app.state.http_client
        resp = await http_client.get(
            "https://clinicaltrials.gov/api/v2/studies",
            params={"pageSize": 1, "format": "json"},
            timeout=10,
        )
        if resp.status_code != 200:
            ct_status = "degraded"
    except Exception:
        ct_status = "unavailable"

    # Check PubMed
    pm_status = "ok"
    try:
        resp = await http_client.get(
            "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi",
            params={"db": "pubmed", "term": "test", "retmode": "json", "retmax": 1},
            timeout=10,
        )
        if resp.status_code != 200:
            pm_status = "degraded"
    except Exception:
        pm_status = "unavailable"

    overall = "ok"
    if db_status != "ok":
        overall = "degraded"

    return HealthResponse(
        status=overall,
        database=db_status,
        clinicaltrials_api=ct_status,
        pubmed_api=pm_status,
    )
