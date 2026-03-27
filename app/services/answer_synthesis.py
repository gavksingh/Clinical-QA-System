"""LLM-based answer generation with citations using Vertex AI Gemini."""

import json
import logging

from vertexai.generative_models import GenerativeModel, GenerationConfig

from app.models.schemas import SourceResult
from app.prompts.synthesis import SYNTHESIS_SYSTEM_PROMPT, build_synthesis_message

logger = logging.getLogger(__name__)


class SynthesisError(Exception):
    """Raised when answer synthesis fails."""
    pass


async def synthesize_answer(
    question: str,
    sources: list[SourceResult],
    gemini_model: GenerativeModel,
) -> tuple[str, str]:
    """Synthesize an answer from ranked sources using Gemini API.

    Returns (answer_text, confidence_level).
    """
    if not sources:
        return (
            "I was unable to find relevant clinical sources to answer this question. "
            "Please try rephrasing your question or broadening your search criteria.",
            "low",
        )

    sources_dicts = [s.model_dump() for s in sources]

    try:
        response = await gemini_model.generate_content_async(
            [
                SYNTHESIS_SYSTEM_PROMPT + "\n\n" + build_synthesis_message(question, sources_dicts)
            ],
            generation_config=GenerationConfig(
                max_output_tokens=4096,
                temperature=0.2,
                response_mime_type="application/json",
            ),
        )
    except Exception as exc:
        logger.error("Gemini API error during synthesis: %s", exc)
        raise SynthesisError(f"Failed to synthesize answer: {exc}") from exc

    raw_text = response.text.strip()

    # Try to parse as JSON
    try:
        parsed = json.loads(raw_text)
        answer = parsed.get("answer", raw_text)
        confidence = parsed.get("confidence", "medium")
    except json.JSONDecodeError:
        # If Gemini didn't return JSON, use the raw text
        answer = raw_text
        confidence = "medium"

    # Validate confidence level
    if confidence not in ("high", "medium", "low"):
        confidence = "medium"

    return answer, confidence
