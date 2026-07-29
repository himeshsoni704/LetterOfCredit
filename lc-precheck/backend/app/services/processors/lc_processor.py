"""LC (Letter of Credit) processor — extracts SWIFT MT700 fields."""

from __future__ import annotations

from typing import Any

from app.services.processors import DocumentProcessor, register_processor
from app.services.rule_engine import RuleCheckResult


class LCProcessor(DocumentProcessor):
    doc_type = "lc"
    required_fields = [
        "lc_reference_number", "beneficiary", "applicant", "currency",
        "amount", "issue_date", "expiry_date", "latest_shipment_date",
        "port_of_loading", "port_of_discharge", "goods_description",
        "required_documents", "partial_shipments", "transhipment",
        "amount_tolerance",
    ]
    extraction_schema = {
        "type": "object",
        "properties": {
            f: {
                "type": "object",
                "properties": {
                    "value": {"type": "string"},
                    "confidence": {"type": "number"},
                    "snippet": {"type": "string"},
                    "page": {"type": "integer"},
                },
            }
            for f in required_fields
        },
    }

    async def extract(self, file_bytes: bytes, file_name: str) -> list[dict[str, Any]]:
        # Delegate to existing extraction service (SWIFT parser + Claude fallback)
        from app.services.extraction_service import extraction_service
        return await extraction_service.extract_document(file_bytes, "lc", file_name)

    def validate(
        self, extracted: dict[str, str], lc_requirements: dict[str, Any]
    ) -> list[RuleCheckResult]:
        # LC is the reference document — it doesn't validate against itself
        return []


register_processor(LCProcessor())
