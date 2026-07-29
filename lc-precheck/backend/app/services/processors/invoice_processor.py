"""Commercial Invoice processor — extraction schema + validation rules."""

from __future__ import annotations

from typing import Any

from app.services.processors import DocumentProcessor, register_processor
from app.services.rule_engine import (
    RuleCheckResult,
    get_effective_value,
    normalize_amount,
    parse_date,
)


class CommercialInvoiceProcessor(DocumentProcessor):
    doc_type = "commercial_invoice"
    required_fields = [
        "invoice_number", "invoice_date", "seller", "buyer",
        "amount", "currency", "quantity", "unit",
        "goods_description", "port_of_loading", "port_of_discharge",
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
            file_bytes, "commercial_invoice", file_name
        )

    def validate(
        self, extracted: dict[str, str], lc_requirements: dict[str, Any]
    ) -> list[RuleCheckResult]:
        results: list[RuleCheckResult] = []

        # --- Amount check ---
        lc_amount = lc_requirements.get("amount")
        invoice_amount_str = get_effective_value(
            extracted, "amount", "total_amount", "invoice_amount"
        )
        invoice_amount = normalize_amount(invoice_amount_str)
        if lc_amount is not None and invoice_amount is not None:
            tolerance_pct = lc_requirements.get("amount_tolerance", 10.0)
            max_allowed = float(lc_amount) * (1 + float(tolerance_pct) / 100)
            status = "pass" if invoice_amount <= max_allowed else "fail"
            results.append(
                RuleCheckResult(
                    rule_code="AMOUNT_MATCH",
                    rule_description="Invoice amount must not exceed LC amount (with tolerance)",
                    rule_type="amount",
                    status=status,
                    severity="major",
                    expected_value=f"{lc_requirements.get('currency', 'USD')} {lc_amount:,.2f} (+{tolerance_pct}% = {max_allowed:,.2f})",
                    actual_value=f"{lc_requirements.get('currency', 'USD')} {invoice_amount:,.2f}",
                    explanation=(
                        "Invoice amount is within the LC amount tolerance."
                        if status == "pass"
                        else f"Invoice amount {invoice_amount:,.2f} exceeds max allowed {max_allowed:,.2f}."
                    ),
                )
            )
        elif lc_amount is not None and invoice_amount_str:
            results.append(
                RuleCheckResult(
                    rule_code="AMOUNT_MATCH",
                    rule_description="Invoice amount vs LC amount",
                    rule_type="amount",
                    status="warning",
                    severity="major",
                    expected_value=str(lc_amount),
                    actual_value=invoice_amount_str,
                    explanation="Could not parse invoice amount for comparison.",
                )
            )

        # --- Invoice date check ---
        lc_issue_date = lc_requirements.get("issue_date")
        invoice_date_str = get_effective_value(extracted, "invoice_date", "date")
        invoice_date = parse_date(invoice_date_str)
        if lc_issue_date and invoice_date:
            lc_date = parse_date(lc_issue_date) if isinstance(lc_issue_date, str) else lc_issue_date
            if lc_date:
                status = "pass" if invoice_date >= lc_date else "fail"
                results.append(
                    RuleCheckResult(
                        rule_code="INVOICE_DATE",
                        rule_description="Invoice date must not be before LC issue date",
                        rule_type="date",
                        status=status,
                        severity="major",
                        expected_value=f"On or after {lc_date.isoformat()}",
                        actual_value=invoice_date.isoformat(),
                        explanation=(
                            "Invoice date is valid relative to LC issue date."
                            if status == "pass"
                            else f"Invoice date {invoice_date} is before LC issue date {lc_date}."
                        ),
                    )
                )

        # --- Quantity check (will be cross-checked with packing list externally) ---

        return results


register_processor(CommercialInvoiceProcessor())
