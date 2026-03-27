"""Tests for services: aggregator, query understanding, query router."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.models.schemas import ParsedQuery, SourceResult
from app.services.aggregator import build_citations, deduplicate_sources, rank_sources
from app.services.query_router import route_query


# --- Query Router Tests ---


def test_route_query_trial_discovery():
    query = ParsedQuery(intent="trial_discovery", original_question="test")
    sources = route_query(query)
    assert "clinicaltrials" in sources
    assert "pubmed" in sources


def test_route_query_evidence_review():
    query = ParsedQuery(intent="evidence_review", original_question="test")
    sources = route_query(query)
    assert sources[0] == "pubmed"


def test_route_query_with_preference():
    query = ParsedQuery(intent="general", original_question="test")
    sources = route_query(query, source_preference="pubmed")
    assert sources == ["pubmed"]


def test_route_query_both_preference():
    query = ParsedQuery(intent="general", original_question="test")
    sources = route_query(query, source_preference="both")
    assert len(sources) == 2


# --- Deduplication Tests ---


def test_deduplicate_by_id():
    sources = [
        SourceResult(source_type="clinicaltrials", external_id="NCT001", title="Study A", url="url1"),
        SourceResult(source_type="clinicaltrials", external_id="NCT001", title="Study A Copy", url="url2"),
    ]
    result = deduplicate_sources(sources)
    assert len(result) == 1


def test_deduplicate_by_title_similarity():
    sources = [
        SourceResult(
            source_type="pubmed",
            external_id="PM001",
            title="Metformin efficacy in type 2 diabetes: a review",
            url="url1",
        ),
        SourceResult(
            source_type="clinicaltrials",
            external_id="NCT001",
            title="Metformin efficacy in type 2 diabetes: a review article",
            url="url2",
        ),
    ]
    result = deduplicate_sources(sources)
    assert len(result) == 1


def test_no_false_dedup():
    sources = [
        SourceResult(source_type="pubmed", external_id="PM001", title="Metformin for diabetes", url="u1"),
        SourceResult(source_type="pubmed", external_id="PM002", title="Insulin therapy in pregnancy", url="u2"),
    ]
    result = deduplicate_sources(sources)
    assert len(result) == 2


# --- Ranking Tests ---


def test_rank_sources_prefers_recent():
    older = SourceResult(
        source_type="pubmed",
        external_id="PM001",
        title="Old Study",
        url="u1",
        snippet="x" * 200,
        metadata={"publication_date": "2016 Jan"},
    )
    newer = SourceResult(
        source_type="pubmed",
        external_id="PM002",
        title="New Study",
        url="u2",
        snippet="x" * 200,
        metadata={"publication_date": "2024 Jun"},
    )
    ranked = rank_sources([older, newer])
    assert ranked[0].external_id == "PM002"


def test_rank_sources_prefers_phase3():
    phase1 = SourceResult(
        source_type="clinicaltrials",
        external_id="NCT001",
        title="Phase 1",
        url="u1",
        snippet="x" * 200,
        metadata={"phases": ["PHASE1"], "start_date": "2024-01"},
    )
    phase3 = SourceResult(
        source_type="clinicaltrials",
        external_id="NCT002",
        title="Phase 3",
        url="u2",
        snippet="x" * 200,
        metadata={"phases": ["PHASE3"], "start_date": "2024-01"},
    )
    ranked = rank_sources([phase1, phase3])
    assert ranked[0].external_id == "NCT002"


# --- Citation Building Tests ---


def test_build_citations():
    sources = [
        SourceResult(source_type="pubmed", external_id="PM001", title="Title A", url="url1", snippet="Snip A"),
        SourceResult(source_type="clinicaltrials", external_id="NCT001", title="Title B", url="url2", snippet="Snip B"),
    ]
    citations = build_citations(sources)
    assert len(citations) == 2
    assert citations[0].id == 1
    assert citations[0].source == "pubmed"
    assert citations[1].id == 2
    assert citations[1].identifier == "NCT001"
