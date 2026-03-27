"""LLM-based query parser using Vertex AI Gemini."""

import json
import logging

from vertexai.generative_models import GenerativeModel, GenerationConfig

from app.models.schemas import ParsedQuery
from app.prompts.query_parse import QUERY_PARSE_SYSTEM_PROMPT, build_query_parse_message
from app.utils.mesh_mapper import map_to_mesh

logger = logging.getLogger(__name__)


class QueryParseError(Exception):
    """Raised when query parsing fails."""
    pass


async def parse_query(
    question: str,
    gemini_model: GenerativeModel,
) -> ParsedQuery:
    """Parse a natural language clinical question into structured search parameters.

    Uses Gemini API to extract condition, intervention, phase, intent, etc.
    Then maps extracted terms to MeSH descriptors where possible.
    """
    try:
        response = await gemini_model.generate_content_async(
            [
                QUERY_PARSE_SYSTEM_PROMPT + "\n\n" + build_query_parse_message(question)
            ],
            generation_config=GenerationConfig(
                max_output_tokens=512,
                temperature=0,
                response_mime_type="application/json",
            ),
        )
    except Exception as exc:
        logger.error("Gemini API error during query parsing: %s", exc)
        raise QueryParseError(f"Failed to parse query: {exc}") from exc

    # Extract JSON from response
    raw_text = response.text.strip()
    try:
        parsed = json.loads(raw_text)
    except json.JSONDecodeError:
        logger.warning("Failed to parse Gemini response as JSON: %s", raw_text)
        return ParsedQuery(original_question=question)

    # Map terms to MeSH
    terms_to_map = []
    if parsed.get("condition"):
        terms_to_map.append(parsed["condition"])
    if parsed.get("intervention"):
        terms_to_map.append(parsed["intervention"])
    mesh_terms = map_to_mesh(terms_to_map) if terms_to_map else []

    return ParsedQuery(
        condition=parsed.get("condition"),
        intervention=parsed.get("intervention"),
        study_phase=parsed.get("study_phase"),
        date_range=parsed.get("date_range"),
        intent=parsed.get("intent", "general"),
        mesh_terms=mesh_terms,
        original_question=question,
    )
