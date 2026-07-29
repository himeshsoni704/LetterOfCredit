"""Packing List processor — extraction schema + validation rules."""

from __future__ import annotations

import re
from typing import Any

from app.services.processors import DocumentProcessor, register_processor
from app.services.rule_engine import RuleCheckResult, get_effective_value


class PackingListProcessor(DocumentProcessor):
    doc_type = "packing_list"
    required_fields = [
        "packing_list_number", "date", "quantity",
        "total_packages", "gross_weight", "net_weight",
        "goods_description",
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
            file_bytes, "packing_list", file_name
        )

    def validate(
        self, extracted: dict[str, str], lc_requirements: dict[str, Any]
    ) -> list[RuleCheckResult]:
        results: list[RuleCheckResult] = []

        # --- Quantity cross-check with invoice (passed via lc_requirements) ---
        invoice_qty = lc_requirements.get("_invoice_quantity")
        pack_qty = get_effective_value(
            extracted, "quantity", "total_quantity", "total_packages"
        )
        if invoice_qty and pack_qty:
            inv_num = re.sub(r"[^\d.]", "", str(invoice_qty))
            pack_num = re.sub(r"[^\d.]", "", str(pack_qty))
            try:
                match = float(inv_num) == float(pack_num)
                results.append(
                    RuleCheckResult(
                        rule_code="QUANTITY_MATCH",
                        rule_description="Invoice quantity must match packing list quantity",
                        rule_type="quantity",
                        status="pass" if match else "fail",
                        severity="major" if not match else "minor",
                        expected_value=str(invoice_qty),
                        actual_value=str(pack_qty),
                        explanation=(
                            "Quantities match between invoice and packing list."
                            if match
                            else f"Quantity mismatch: invoice shows {invoice_qty}, packing list shows {pack_qty}."
                        ),
                    )
                )
            except ValueError:
                pass

        return results


register_processor(PackingListProcessor())
