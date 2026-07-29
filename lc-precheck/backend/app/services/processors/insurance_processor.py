"""Insurance Certificate processor — extraction schema + validation rules."""

from __future__ import annotations

from typing import Any

from app.services.processors import DocumentProcessor, register_processor
from app.services.rule_engine import RuleCheckResult, get_effective_value, normalize_amount


class InsuranceCertificateProcessor(DocumentProcessor):
    doc_type = "insurance_certificate"
    required_fields = [
        "policy_number", "insured_amount", "currency",
        "insured_party", "coverage_type", "issue_date",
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
            file_bytes, "insurance_certificate", file_name
        )

    def validate(
        self, extracted: dict[str, str], lc_requirements: dict[str, Any]
    ) -> list[RuleCheckResult]:
        results: list[RuleCheckResult] = []

        # --- Insured amount >= LC amount check (insurance must cover full CIF value) ---
        lc_amount = lc_requirements.get("amount")
        insured_amount_str = get_effective_value(
            extracted, "insured_amount", "coverage_amount", "sum_insured"
        )
        insured_amount = normalize_amount(insured_amount_str)
        if lc_amount is not None and insured_amount is not None:
            status = "pass" if insured_amount >= float(lc_amount) else "fail"
            results.append(
                RuleCheckResult(
                    rule_code="INSURANCE_COVERAGE",
                    rule_description="Insurance must cover at least the full LC amount",
                    rule_type="amount",
                    status=status,
                    severity="major",
                    expected_value=f">= {lc_requirements.get('currency', 'USD')} {float(lc_amount):,.2f}",
                    actual_value=f"{lc_requirements.get('currency', 'USD')} {insured_amount:,.2f}",
                    explanation=(
                        "Insurance coverage meets or exceeds the LC amount."
                        if status == "pass"
                        else f"Insurance coverage {insured_amount:,.2f} is less than LC amount {float(lc_amount):,.2f}."
                    ),
                )
            )

        return results


register_processor(InsuranceCertificateProcessor())
