"""Unknown-document lookup agent.

This is stage 3b of the pipeline — when the classifier returns low confidence,
the lookup agent attempts to identify the document type and propose a field schema.

CRITICAL DESIGN RULE:
  - This agent only answers "what is this document and how do I read it"
  - It NEVER answers "does this document comply"
  - Everything it returns is tagged unverified_needs_human_review
  - The rule engine refuses to score any document with that status

Uses LLM knowledge first, web search only as a fallback tool for genuinely
unfamiliar document types. The agent output is non-binding — a human must
confirm the type and fields before it enters the compliance pipeline.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger(__name__)


@dataclass
class LookupResult:
    proposed_type: str
    proposed_fields: list[str]
    status: str = "unverified_needs_human_review"
    source: str = "lookup_agent"
    explanation: str = ""


async def handle_unknown_document(
    text_sample: str,
    file_name: str = "unknown_document",
) -> LookupResult:
    """Attempt to identify an unknown document type using LLM knowledge.

    Web search integration (LangChain) is a future enhancement — currently
    uses direct LLM prompting which is sufficient for most trade documents.

    Everything returned is hard-tagged unverified_needs_human_review and
    excluded from automated compliance scoring until a human confirms.
    """
    from app.core.config import get_settings
    settings = get_settings()

    # Try LLM-based identification
    if settings.anthropic_api_key:
        try:
            return await _identify_with_llm(text_sample, file_name)
        except Exception as exc:
            logger.warning("LLM lookup failed: %s", exc)

    # Fallback: return generic unknown result
    return LookupResult(
        proposed_type="unknown",
        proposed_fields=[],
        explanation=(
            "Could not identify this document type. Please manually specify "
            "the document type and verify extracted fields."
        ),
    )


async def _identify_with_llm(text_sample: str, file_name: str) -> LookupResult:
    """Use LLM to identify document type and propose extraction fields."""
    import json
    import re

    from app.core.config import get_settings
    import anthropic

    settings = get_settings()
    client = anthropic.Anthropic(api_key=settings.anthropic_api_key)

    prompt = (
        "You are a trade finance document specialist. You are given a text excerpt "
        "from an unfamiliar document that was uploaded as part of a Letter of Credit "
        "transaction.\n\n"
        f"File name: {file_name}\n"
        f"Text excerpt (first 2000 chars):\n{text_sample[:2000]}\n\n"
        "Tasks:\n"
        "1. Identify the most likely document type (e.g., 'weight_certificate', "
        "'fumigation_certificate', 'quality_certificate', etc.)\n"
        "2. List the key fields that should be extracted from this type of document\n"
        "3. Briefly explain what this document is used for in trade finance\n\n"
        "Respond ONLY with a JSON object:\n"
        "{\n"
        '  "proposed_type": "string",\n'
        '  "proposed_fields": ["field1", "field2", ...],\n'
        '  "explanation": "Brief description of this document type"\n'
        "}"
    )

    message = client.messages.create(
        model="claude-3-5-haiku-20241022",
        max_tokens=500,
        messages=[{"role": "user", "content": prompt}],
    )

    response_text = message.content[0].text.strip()
    json_match = re.search(r'\{[^}]*\}', response_text, re.DOTALL)
    if json_match:
        data = json.loads(json_match.group())
        return LookupResult(
            proposed_type=data.get("proposed_type", "unknown"),
            proposed_fields=data.get("proposed_fields", []),
            explanation=data.get("explanation", ""),
            source="lookup_agent",
            status="unverified_needs_human_review",
        )

    return LookupResult(
        proposed_type="unknown",
        proposed_fields=[],
        explanation="LLM could not parse document type.",
    )


# --- Future: LangChain agent with web search tool ---
#
# When Google Custom Search API credentials are configured, this module
# will use a LangChain agent with a web_search tool as a fallback for
# documents the LLM doesn't recognize from its training data.
#
# from langchain.agents import initialize_agent
# from langchain.tools import Tool
#
# lookup_agent = initialize_agent(
#     tools=[
#         Tool(
#             name="web_search",
#             func=google_search,
#             description="Search for info on unfamiliar trade document types",
#         ),
#     ],
#     llm=claude_llm,
#     agent="zero-shot-react-description",
# )
#
# The key invariant: everything this agent returns gets a hard
# "unverified_needs_human_review" tag. The rule engine in stage 5
# refuses to run automated scoring on any document carrying that status.
