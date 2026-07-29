"""Bill of Lading processor — extraction schema + validation rules."""

from __future__ import annotations

from typing import Any

from app.services.processors import DocumentProcessor, register_processor
from app.services.rule_engine import (
    RuleCheckResult,
    get_effective_value,
    parse_date,
    ports_match,
)


class BillOfLadingProcessor(DocumentProcessor):
    doc_type = "bill_of_lading"
    required_fields = [
        "bl_number", "shipment_date", "on_board_date",
        "port_of_loading", "port_of_discharge",
        "shipper", "consignee", "notify_party",
        "vessel_name", "container_numbers",
        "quantity", "goods_description",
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
            file_bytes, "bill_of_lading", file_name
        )

    def validate(
        self, extracted: dict[str, str], lc_requirements: dict[str, Any]
    ) -> list[RuleCheckResult]:
        results: list[RuleCheckResult] = []

        # --- Shipment date check ---
        latest_shipment = lc_requirements.get("latest_shipment_date")
        shipment_date_str = get_effective_value(
            extracted, "shipment_date", "on_board_date", "date_of_shipment"
        )
        shipment_date = parse_date(shipment_date_str)
        if latest_shipment and shipment_date:
            lc_date = parse_date(latest_shipment) if isinstance(latest_shipment, str) else latest_shipment
            if lc_date:
                status = "pass" if shipment_date <= lc_date else "fail"
                results.append(
                    RuleCheckResult(
                        rule_code="SHIPMENT_DATE",
                        rule_description="Shipment date must be on or before latest shipment date",
                        rule_type="date",
                        status=status,
                        severity="major",
                        expected_value=f"On or before {lc_date.isoformat()}",
                        actual_value=shipment_date.isoformat(),
                        explanation=(
                            "Shipment date is within the LC latest shipment date."
                            if status == "pass"
                            else f"Shipment date {shipment_date} is after LC latest shipment date {lc_date}."
                        ),
                    )
                )

        # --- Port of loading check ---
        lc_loading = lc_requirements.get("port_of_loading")
        bol_loading = get_effective_value(
            extracted, "port_of_loading", "loading_port", "place_of_receipt"
        )
        if lc_loading and bol_loading:
            match = ports_match(lc_loading, bol_loading)
            results.append(
                RuleCheckResult(
                    rule_code="PORT_LOADING",
                    rule_description="Port of loading must match LC",
                    rule_type="port",
                    status="pass" if match else "fail",
                    severity="major",
                    expected_value=lc_loading,
                    actual_value=bol_loading,
                    explanation=(
                        "Port of loading matches the LC."
                        if match
                        else f"B/L port of loading ({bol_loading}) does not match LC ({lc_loading})."
                    ),
                )
            )

        # --- Port of discharge check ---
        lc_discharge = lc_requirements.get("port_of_discharge")
        bol_discharge = get_effective_value(
            extracted, "port_of_discharge", "discharge_port", "place_of_delivery"
        )
        if lc_discharge and bol_discharge:
            match = ports_match(lc_discharge, bol_discharge)
            results.append(
                RuleCheckResult(
                    rule_code="PORT_DISCHARGE",
                    rule_description="Port of discharge must match LC",
                    rule_type="port",
                    status="pass" if match else "fail",
                    severity="major",
                    expected_value=lc_discharge,
                    actual_value=bol_discharge,
                    explanation=(
                        "Port of discharge matches the LC."
                        if match
                        else f"B/L port of discharge ({bol_discharge}) does not match LC ({lc_discharge})."
                    ),
                )
            )

        return results


register_processor(BillOfLadingProcessor())
