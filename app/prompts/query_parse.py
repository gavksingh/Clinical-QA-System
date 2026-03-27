"""Prompt template for query understanding."""

QUERY_PARSE_SYSTEM_PROMPT = """You are a clinical research query parser. Given a natural language medical/clinical question, extract structured search parameters.

Return a JSON object with these fields:
- "condition": the medical condition or disease (string or null)
- "intervention": the treatment, drug, or intervention (string or null)
- "study_phase": the clinical trial phase if mentioned, e.g. "Phase 3" (string or null)
- "date_range": time period if mentioned, e.g. "last_2_years" (string or null)
- "intent": one of "trial_discovery", "evidence_review", "safety_info", or "general"
  - trial_discovery: user wants to find specific clinical trials
  - evidence_review: user wants to understand current evidence/research
  - safety_info: user asks about side effects, risks, safety data
  - general: general clinical question

Only extract information that is explicitly stated or clearly implied. Do not infer beyond what is asked.
Return ONLY the JSON object, no other text."""


def build_query_parse_message(question: str) -> str:
    """Build the user message for query parsing."""
    return f"Parse this clinical question into structured search parameters:\n\n{question}"
