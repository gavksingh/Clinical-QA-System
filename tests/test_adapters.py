"""Tests for ClinicalTrials.gov and PubMed adapters."""

import httpx
import pytest

from app.adapters.clinical_trials import ClinicalTrialsAdapter
from app.adapters.pubmed import PubMedAdapter
from app.models.schemas import ParsedQuery


# --- Sample API Responses ---

CLINICAL_TRIALS_RESPONSE = {
    "studies": [
        {
            "protocolSection": {
                "identificationModule": {
                    "nctId": "NCT12345678",
                    "briefTitle": "Metformin for Type 2 Diabetes Prevention",
                },
                "statusModule": {
                    "overallStatus": "RECRUITING",
                    "startDateStruct": {"date": "2024-01-15"},
                },
                "designModule": {
                    "phases": ["PHASE3"],
                    "enrollmentInfo": {"count": 500},
                },
                "descriptionModule": {
                    "briefSummary": "A study evaluating metformin in diabetes prevention.",
                },
                "conditionsModule": {"conditions": ["Type 2 Diabetes"]},
                "armsInterventionsModule": {
                    "interventions": [{"name": "Metformin", "type": "DRUG"}]
                },
                "sponsorCollaboratorsModule": {
                    "leadSponsor": {"name": "NIH", "class": "NIH"}
                },
            }
        }
    ]
}

PUBMED_ESEARCH_RESPONSE = {
    "esearchresult": {
        "count": "1",
        "retmax": "1",
        "idlist": ["38123456"],
    }
}

PUBMED_EFETCH_XML = b"""<?xml version="1.0" ?>
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>38123456</PMID>
      <Article>
        <ArticleTitle>Metformin efficacy in type 2 diabetes: a systematic review</ArticleTitle>
        <Abstract>
          <AbstractText>This systematic review evaluates the efficacy of metformin as a first-line treatment for type 2 diabetes mellitus.</AbstractText>
        </Abstract>
        <AuthorList>
          <Author>
            <LastName>Smith</LastName>
            <Initials>JA</Initials>
          </Author>
          <Author>
            <LastName>Jones</LastName>
            <Initials>BK</Initials>
          </Author>
        </AuthorList>
        <Journal>
          <Title>The Lancet Diabetes &amp; Endocrinology</Title>
          <JournalIssue>
            <PubDate>
              <Year>2024</Year>
              <Month>Mar</Month>
            </PubDate>
          </JournalIssue>
        </Journal>
      </Article>
    </MedlineCitation>
    <PubmedData>
      <ArticleIdList>
        <ArticleId IdType="pubmed">38123456</ArticleId>
        <ArticleId IdType="doi">10.1016/example-doi</ArticleId>
      </ArticleIdList>
    </PubmedData>
  </PubmedArticle>
</PubmedArticleSet>"""


# --- ClinicalTrials Adapter Tests ---


@pytest.mark.asyncio
async def test_clinical_trials_search(httpx_mock):
    """Test ClinicalTrials.gov adapter returns parsed results."""
    httpx_mock.add_response(json=CLINICAL_TRIALS_RESPONSE)

    query = ParsedQuery(
        condition="type 2 diabetes",
        intervention="metformin",
        intent="trial_discovery",
        original_question="What trials exist for metformin in type 2 diabetes?",
    )

    async with httpx.AsyncClient() as client:
        adapter = ClinicalTrialsAdapter(client)
        results = await adapter.search(query, max_results=10)

    assert len(results) == 1
    result = results[0]
    assert result.source_type == "clinicaltrials"
    assert result.external_id == "NCT12345678"
    assert "Metformin" in result.title
    assert "clinicaltrials.gov" in result.url
    assert result.metadata["overall_status"] == "RECRUITING"
    assert "PHASE3" in result.metadata["phases"]


@pytest.mark.asyncio
async def test_clinical_trials_empty_response(httpx_mock):
    """Test adapter handles empty results gracefully."""
    httpx_mock.add_response(json={"studies": []})

    query = ParsedQuery(original_question="nonexistent condition xyz")

    async with httpx.AsyncClient() as client:
        adapter = ClinicalTrialsAdapter(client)
        results = await adapter.search(query)

    assert results == []


@pytest.mark.asyncio
async def test_clinical_trials_api_error(httpx_mock):
    """Test adapter returns empty list on API error."""
    httpx_mock.add_response(status_code=500)

    query = ParsedQuery(original_question="test query")

    async with httpx.AsyncClient() as client:
        adapter = ClinicalTrialsAdapter(client)
        results = await adapter.search(query)

    assert results == []


# --- PubMed Adapter Tests ---


@pytest.mark.asyncio
async def test_pubmed_search(httpx_mock):
    """Test PubMed adapter two-step search returns parsed results."""
    # Mock ESearch then EFetch (order matters)
    httpx_mock.add_response(json=PUBMED_ESEARCH_RESPONSE)
    httpx_mock.add_response(content=PUBMED_EFETCH_XML)

    query = ParsedQuery(
        condition="type 2 diabetes",
        intervention="metformin",
        intent="evidence_review",
        original_question="What is the efficacy of metformin for type 2 diabetes?",
    )

    async with httpx.AsyncClient() as client:
        adapter = PubMedAdapter(client)
        results = await adapter.search(query, max_results=5)

    assert len(results) == 1
    result = results[0]
    assert result.source_type == "pubmed"
    assert result.external_id == "38123456"
    assert "Metformin" in result.title
    assert "pubmed.ncbi.nlm.nih.gov" in result.url
    assert result.metadata["journal"] == "The Lancet Diabetes & Endocrinology"
    assert result.metadata["doi"] == "10.1016/example-doi"
    assert len(result.metadata["authors"]) == 2


@pytest.mark.asyncio
async def test_pubmed_no_results(httpx_mock):
    """Test PubMed adapter with no ESearch results."""
    httpx_mock.add_response(json={"esearchresult": {"idlist": []}})

    query = ParsedQuery(original_question="nonexistent xyz")

    async with httpx.AsyncClient() as client:
        adapter = PubMedAdapter(client)
        results = await adapter.search(query)

    assert results == []


@pytest.mark.asyncio
async def test_pubmed_esearch_error(httpx_mock):
    """Test PubMed adapter handles ESearch error."""
    httpx_mock.add_response(status_code=429)

    query = ParsedQuery(original_question="test")

    async with httpx.AsyncClient() as client:
        adapter = PubMedAdapter(client)
        results = await adapter.search(query)

    assert results == []
