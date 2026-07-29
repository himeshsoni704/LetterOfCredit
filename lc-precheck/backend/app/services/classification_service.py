"""Auto-classification service for uploaded documents.

Stage 2 of the pipeline: takes raw file bytes and returns a classification
(doc_type + confidence). Uses fast heuristics first, then LLM if needed.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Known document type keywords for heuristic matching
HEURISTIC_PATTERNS: dict[str, list[str]] = {
    "lc": [
        r"F20:\s*Documentary Credit",
        r"MT\s*700",
        r"IRREVOCABLE\s+.*CREDIT",
        r"F31C:\s*Date of Issue",
        r"F32B:\s*Currency",
        r"Documentary Credit Number",
    ],
    "commercial_invoice": [
        r"(?i)commercial\s+invoice",
        r"(?i)invoice\s+no\.?\s*[:\-]",
        r"(?i)invoice\s+number",
        r"(?i)tax\s+invoice",
        r"(?i)proforma\s+invoice",
    ],
    "bill_of_lading": [
        r"(?i)bill\s+of\s+lading",
        r"(?i)B/?L\s+(?:No|Number)",
        r"(?i)shipped\s+on\s+board",
        r"(?i)sea\s+waybill",
        r"(?i)port\s+of\s+(?:loading|discharge)",
    ],
    "packing_list": [
        r"(?i)packing\s+list",
        r"(?i)gross\s+weight",
        r"(?i)net\s+weight",
        r"(?i)total\s+packages",
        r"(?i)carton\s+(?:no|number)",
    ],
    "insurance_certificate": [
        r"(?i)insurance\s+(?:certificate|policy)",
        r"(?i)sum\s+insured",
        r"(?i)insured\s+(?:amount|value)",
        r"(?i)coverage\s+type",
        r"(?i)marine\s+(?:insurance|cargo)",
    ],
    "certificate_of_origin": [
        r"(?i)certificate\s+of\s+origin",
        r"(?i)country\s+of\s+origin",
        r"(?i)chamber\s+of\s+commerce",
        r"(?i)origin\s+certificate",
    ],
    "inspection_certificate": [
        r"(?i)inspection\s+certificate",
        r"(?i)certificate\s+of\s+(?:weight|inspection|quality)",
        r"(?i)weight\s+certificate",
        r"(?i)carrier\s+certificate",
    ],
}


@dataclass
class ClassificationResult:
    doc_type: str
    confidence: float
    source: str  # "heuristic" | "llm" | "lookup_agent"


class ClassificationService:
    """Classifies uploaded documents into known types."""

    def __init__(self) -> None:
        self._anthropic = None
        if settings.anthropic_api_key:
            try:
                import anthropic
                self._anthropic = anthropic.Anthropic(api_key=settings.anthropic_api_key)
            except Exception as exc:
                logger.warning("Anthropic init failed for classifier: %s", exc)

    def classify_by_heuristic(self, text: str) -> ClassificationResult:
        """Fast regex-based classification. Returns best match + confidence."""
        scores: dict[str, int] = {}
        for doc_type, patterns in HEURISTIC_PATTERNS.items():
            hit_count = sum(1 for p in patterns if re.search(p, text))
            if hit_count > 0:
                scores[doc_type] = hit_count

        if not scores:
            return ClassificationResult(doc_type="unknown", confidence=0.0, source="heuristic")

        best_type = max(scores, key=scores.get)  # type: ignore[arg-type]
        best_count = scores[best_type]
        total_patterns = len(HEURISTIC_PATTERNS[best_type])
        confidence = min(best_count / max(total_patterns, 1), 1.0)
        # Boost confidence if multiple strong matches
        if best_count >= 3:
            confidence = min(confidence + 0.2, 1.0)

        return ClassificationResult(
            doc_type=best_type, confidence=round(confidence, 2), source="heuristic"
        )

    async def classify(self, file_bytes: bytes, file_name: str) -> ClassificationResult:
        """Full classification pipeline: heuristic first, LLM fallback."""
        # Decode text for heuristic analysis
        try:
            text = file_bytes.decode("utf-8", errors="ignore")
        except Exception:
            text = ""

        # Try heuristic first (instant, no API cost)
        heuristic_result = self.classify_by_heuristic(text)
        if heuristic_result.confidence >= 0.6:
            logger.info(
                "Heuristic classified %s as %s (%.0f%%)",
                file_name, heuristic_result.doc_type, heuristic_result.confidence * 100,
            )
            return heuristic_result

        # LLM fallback for ambiguous cases
        if self._anthropic:
            return await self._classify_with_llm(text[:3000], file_name)

        # No LLM available — use best heuristic guess
        if heuristic_result.doc_type != "unknown":
            return heuristic_result

        return ClassificationResult(doc_type="unknown", confidence=0.0, source="heuristic")

    async def _classify_with_llm(self, text_sample: str, file_name: str) -> ClassificationResult:
        """Use a cheap LLM call to classify an ambiguous document."""
        try:
            valid_types = list(HEURISTIC_PATTERNS.keys())
            prompt = (
                "You are a trade document classifier. Given the following text excerpt from a document, "
                "identify the document type.\n\n"
                f"File name: {file_name}\n"
                f"Text excerpt:\n{text_sample}\n\n"
                f"Valid types: {', '.join(valid_types)}, unknown\n\n"
                "Respond with ONLY a JSON object: {\"doc_type\": \"...\", \"confidence\": 0.0-1.0}\n"
                "If you are not confident, use doc_type: \"unknown\"."
            )

            message = self._anthropic.messages.create(
                model="claude-3-5-haiku-20241022",  # cheap/fast model
                max_tokens=100,
                messages=[{"role": "user", "content": prompt}],
            )

            import json
            response_text = message.content[0].text.strip()
            # Parse JSON from response
            json_match = re.search(r'\{[^}]+\}', response_text)
            if json_match:
                data = json.loads(json_match.group())
                return ClassificationResult(
                    doc_type=data.get("doc_type", "unknown"),
                    confidence=float(data.get("confidence", 0.5)),
                    source="llm",
                )
        except Exception as exc:
            logger.warning("LLM classification failed: %s", exc)

        return ClassificationResult(doc_type="unknown", confidence=0.0, source="llm")


classification_service = ClassificationService()
