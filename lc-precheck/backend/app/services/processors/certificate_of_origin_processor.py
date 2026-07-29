"""Certificate of Origin processor — extraction schema + validation rules."""

from __future__ import annotations

from typing import Any

from app.services.processors import DocumentProcessor, register_processor
from app.services.rule_engine import RuleCheckResult, get_effective_value


class CertificateOfOriginProcessor(DocumentProcessor):
    doc_type = "certificate_of_origin"
    required_fields = [
        "certificate_number", "exporter", "consignee",
        "country_of_origin", "goods_description",
        "issuing_authority", "issue_date",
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
        from app.services.extraction_service import extraction_service
        return await extraction_service.extract_document(
            file_bytes, "certificate_of_origin", file_name
        )

    def validate(
        self, extracted: dict[str, str], lc_requirements: dict[str, Any]
    ) -> list[RuleCheckResult]:
        results: list[RuleCheckResult] = []

        # --- Issuing authority check (must be Chamber of Commerce or equivalent) ---
        issuer = get_effective_value(
            extracted, "issuing_authority", "issued_by", "certifying_body"
        )
        if issuer:
            issuer_lower = issuer.lower()
            is_valid = any(
                kw in issuer_lower
                for kw in ["chamber of commerce", "trade authority", "ministry", "customs"]
            )
            results.append(
                RuleCheckResult(
                    rule_code="COO_AUTHORITY",
                    rule_description="Certificate of Origin must be issued by recognized authority",
                    rule_type="document_presence",
                    status="pass" if is_valid else "warning",
                    severity="minor",
                    expected_value="Chamber of Commerce or equivalent authority",
                    actual_value=issuer,
                    explanation=(
                        "Certificate of Origin issued by recognized authority."
                        if is_valid
                        else f"Issuing authority '{issuer}' may not be recognized. Please verify."
                    ),
                )
            )

        return results


register_processor(CertificateOfOriginProcessor())
