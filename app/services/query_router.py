"""Decides which data sources to query based on parsed query."""

import logging

from app.models.schemas import ParsedQuery

logger = logging.getLogger(__name__)


def route_query(parsed_query: ParsedQuery, source_preference: str | None = None) -> list[str]:
    """Determine which adapters to query based on query intent and user preferences.

    Returns a list of source names: ["clinicaltrials", "pubmed"] or a subset.
    """
    # User explicitly requested a specific source
    if source_preference and source_preference != "both":
        if source_preference in ("clinicaltrials", "pubmed"):
            logger.info("Routing to user-preferred source: %s", source_preference)
            return [source_preference]

    # Route based on intent
    intent = parsed_query.intent

    if intent == "trial_discovery":
        # Primarily clinical trials, but include PubMed for context
        return ["clinicaltrials", "pubmed"]

    if intent == "evidence_review":
        # Primarily PubMed literature, but include trials
        return ["pubmed", "clinicaltrials"]

    if intent == "safety_info":
        # Both sources are valuable for safety information
        return ["pubmed", "clinicaltrials"]

    # General: query both
    return ["clinicaltrials", "pubmed"]
