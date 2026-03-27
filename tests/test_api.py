"""Integration tests for API endpoints."""

import pytest


@pytest.mark.asyncio
async def test_health_check(client, httpx_mock):
    """Test GET /api/v1/health returns status."""
    # Mock external API checks (ClinicalTrials + PubMed)
    httpx_mock.add_response(json={"studies": []})
    httpx_mock.add_response(json={"esearchresult": {"count": "0", "idlist": []}})

    response = await client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "database" in data
    assert "clinicaltrials_api" in data
    assert "pubmed_api" in data


@pytest.mark.asyncio
async def test_ask_question(client, httpx_mock, mock_gemini_model):
    """Test POST /api/v1/ask returns a response with citations."""
    # Mock ClinicalTrials.gov
    httpx_mock.add_response(
        json={
            "studies": [
                {
                    "protocolSection": {
                        "identificationModule": {
                            "nctId": "NCT99999999",
                            "briefTitle": "Metformin Trial",
                        },
                        "statusModule": {"overallStatus": "RECRUITING"},
                        "designModule": {"phases": ["PHASE3"], "enrollmentInfo": {"count": 200}},
                        "descriptionModule": {"briefSummary": "Testing metformin."},
                        "conditionsModule": {"conditions": ["Diabetes"]},
                        "armsInterventionsModule": {
                            "interventions": [{"name": "Metformin"}]
                        },
                        "sponsorCollaboratorsModule": {
                            "leadSponsor": {"name": "NIH"}
                        },
                    }
                }
            ]
        },
    )
    # Mock PubMed ESearch
    httpx_mock.add_response(json={"esearchresult": {"idlist": ["99999999"]}})
    # Mock PubMed EFetch
    httpx_mock.add_response(
        content=b"""<?xml version="1.0"?>
<PubmedArticleSet>
  <PubmedArticle>
    <MedlineCitation>
      <PMID>99999999</PMID>
      <Article>
        <ArticleTitle>Metformin Review</ArticleTitle>
        <Abstract><AbstractText>Review of metformin.</AbstractText></Abstract>
        <AuthorList><Author><LastName>Doe</LastName><Initials>J</Initials></Author></AuthorList>
        <Journal><Title>Test Journal</Title><JournalIssue><PubDate><Year>2024</Year></PubDate></JournalIssue></Journal>
      </Article>
    </MedlineCitation>
    <PubmedData><ArticleIdList><ArticleId IdType="pubmed">99999999</ArticleId></ArticleIdList></PubmedData>
  </PubmedArticle>
</PubmedArticleSet>""",
    )

    response = await client.post(
        "/api/v1/ask",
        json={"question": "What trials exist for metformin in type 2 diabetes?"},
    )
    assert response.status_code == 201
    data = response.json()
    assert "question_id" in data
    assert "answer" in data
    assert data["confidence"] in ("high", "medium", "low")
    assert len(data["citations"]) > 0
    assert "metadata" in data


@pytest.mark.asyncio
async def test_get_nonexistent_question(client):
    """Test GET /api/v1/ask/{id} returns 404 for unknown ID."""
    response = await client.get("/api/v1/ask/nonexistent-id")
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_ask_validation_error(client):
    """Test POST /api/v1/ask with invalid body returns 422."""
    response = await client.post("/api/v1/ask", json={"question": "hi"})  # too short
    assert response.status_code == 422
