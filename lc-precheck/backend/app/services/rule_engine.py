"""Pure deterministic validation logic — no LLM calls, no network."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any


@dataclass
class RuleCheckResult:
    rule_code: str
    rule_description: str
    rule_type: str
    status: str  # pass | fail | warning
    severity: str  # major | minor
    expected_value: str | None
    actual_value: str | None
    explanation: str


@dataclass
class TransactionData:
    lc_reference_number: str | None = None
    beneficiary: str | None = None
    applicant: str | None = None
    currency: str | None = None
    amount: float | None = None
    amount_tolerance: float | None = None
    issue_date: date | None = None
    expiry_date: date | None = None
    latest_shipment_date: date | None = None
    port_of_loading: str | None = None
    port_of_discharge: str | None = None
    required_documents: list[str] = field(default_factory=list)


@dataclass
class DocumentData:
    document_type: str
    fields: dict[str, str]  # field_name -> effective value (corrected or extracted)


# Map LC required document keywords to our document types
DOCUMENT_KEYWORD_MAP: dict[str, str] = {
    "invoice": "commercial_invoice",
    "commercial invoice": "commercial_invoice",
    "proforma invoice": "commercial_invoice",
    "packing list": "packing_list",
    "bill of lading": "bill_of_lading",
    "bills of lading": "bill_of_lading",
    "b/l": "bill_of_lading",
    "sea waybill": "bill_of_lading",
    "insurance": "insurance_certificate",
    "insurance policy": "insurance_certificate",
    "insurance certificate": "insurance_certificate",
    "certificate of origin": "certificate_of_origin",
    "origin certificate": "certificate_of_origin",
    "weight certificate": "inspection_certificate",
    "certificate of weight": "inspection_certificate",
    "inspection certificate": "inspection_certificate",
    "carrier certificate": "inspection_certificate",
}


def normalize_port(port: str | None) -> str:
    if not port:
        return ""
    normalized = port.upper().strip()
    # Strip common filler prefixes/qualifiers
    normalized = re.sub(r"\bP\.?R\.?\s*OF\b", "", normalized)
    normalized = re.sub(r"\bU\.?A\.?E\.?\b", "", normalized)
    normalized = re.sub(r"[^A-Z0-9 ]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized


def ports_match(p1: str | None, p2: str | None) -> bool:
    n1 = normalize_port(p1)
    n2 = normalize_port(p2)
    if not n1 or not n2:
        return False
    if n1 in n2 or n2 in n1:
        return True
    # Word token intersection check (ignoring generic words)
    ignore = {"PORT", "SEAPORT", "AIRPORT", "HARBOR", "HARBOUR", "CITY", "OF", "THE", "CHINA", "DUBAI", "UAE"}
    t1 = set(n1.split()) - ignore
    t2 = set(n2.split()) - ignore
    if t1 and t2 and (t1.issubset(t2) or t2.issubset(t1) or bool(t1 & t2)):
        return True
    return False


def normalize_amount(value: str | float | None) -> float | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    val_str = str(value).strip()
    if re.search(r",\d{2}$", val_str):
        # European format e.g. "70100,00" or "70.100,00"
        val_str = val_str.replace(".", "").replace(",", ".")
    else:
        # Standard format e.g. "70,100.00" or "70100"
        val_str = val_str.replace(",", "")
    cleaned = re.sub(r"[^\d.]", "", val_str)
    try:
        return float(cleaned)
    except ValueError:
        return None


def parse_date(value: str | date | None) -> date | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value
    val_str = str(value).strip()
    # Handle SWIFT composite dates like "250926 2025 Sep 26"
    swift_match = re.search(r"(\d{4}\s+[A-Za-z]{3,9}\s+\d{1,2})", val_str)
    if swift_match:
        val_str = swift_match.group(1)
    
    formats = [
        "%Y-%m-%d",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%d-%m-%Y",
        "%Y/%m/%d",
        "%d %b %Y",
        "%d %B %Y",
        "%Y %b %d",
        "%Y %B %d",
        "%y%m%d",
    ]
    for fmt in formats:
        try:
            return datetime.strptime(val_str, fmt).date()
        except ValueError:
            continue
    return None


def get_effective_value(fields: dict[str, str], *keys: str) -> str | None:
    for key in keys:
        if key in fields and fields[key]:
            return fields[key]
    return None


def infer_required_documents(required_docs_text: str | list[str] | None) -> list[str]:
    if not required_docs_text:
        return []
    if isinstance(required_docs_text, list):
        text = " ".join(required_docs_text).lower()
    else:
        text = str(required_docs_text).lower()

    found: set[str] = set()
    for keyword, doc_type in DOCUMENT_KEYWORD_MAP.items():
        if keyword in text:
            found.add(doc_type)
    return sorted(found)


class RuleEngine:
    """Deterministic cross-check engine for LC compliance pre-check."""

    def run_all_checks(
        self,
        transaction: TransactionData,
        documents: list[DocumentData],
    ) -> list[RuleCheckResult]:
        results: list[RuleCheckResult] = []
        doc_map = {d.document_type: d for d in documents}

        results.extend(self._check_missing_documents(transaction, doc_map))
        results.extend(self._check_amount(transaction, doc_map))
        results.extend(self._check_dates(transaction, doc_map))
        results.extend(self._check_ports(transaction, doc_map))
        results.extend(self._check_quantity(doc_map))

        return results

    def _check_missing_documents(
        self, transaction: TransactionData, doc_map: dict[str, DocumentData]
    ) -> list[RuleCheckResult]:
        required = transaction.required_documents or infer_required_documents(
            json.dumps(transaction.required_documents) if transaction.required_documents else None
        )
        if not required:
            # Default checks for common docs when LC list not parsed
            required = ["commercial_invoice", "packing_list", "bill_of_lading"]

        results = []
        for doc_type in required:
            present = doc_type in doc_map
            results.append(
                RuleCheckResult(
                    rule_code="DOC_PRESENCE",
                    rule_description=f"Required document: {doc_type.replace('_', ' ').title()}",
                    rule_type="document_presence",
                    status="pass" if present else "fail",
                    severity="major",
                    expected_value=doc_type,
                    actual_value="uploaded" if present else "missing",
                    explanation=(
                        f"The LC requires a {doc_type.replace('_', ' ')} and it has been uploaded."
                        if present
                        else f"The LC requires a {doc_type.replace('_', ' ')} but none was uploaded."
                    ),
                )
            )
        return results

    def _check_amount(
        self, transaction: TransactionData, doc_map: dict[str, DocumentData]
    ) -> list[RuleCheckResult]:
        results = []
        lc_amount = transaction.amount
        invoice = doc_map.get("commercial_invoice")
        if lc_amount is None or invoice is None:
            return results

        invoice_amount_str = get_effective_value(invoice.fields, "amount", "total_amount", "invoice_amount")
        invoice_amount = normalize_amount(invoice_amount_str)
        if invoice_amount is None:
            return [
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
            ]

        tolerance_pct = transaction.amount_tolerance if transaction.amount_tolerance is not None else 10.0
        max_allowed = lc_amount * (1 + tolerance_pct / 100)
        status = "pass" if invoice_amount <= max_allowed else "fail"
        results.append(
            RuleCheckResult(
                rule_code="AMOUNT_MATCH",
                rule_description="Invoice amount must not exceed LC amount (with tolerance)",
                rule_type="amount",
                status=status,
                severity="major",
                expected_value=f"{transaction.currency or 'USD'} {lc_amount:,.2f} (+{tolerance_pct}% tolerance = {max_allowed:,.2f})",
                actual_value=f"{transaction.currency or 'USD'} {invoice_amount:,.2f}",
                explanation=(
                    "Invoice amount is within the LC amount tolerance."
                    if status == "pass"
                    else f"Invoice amount {invoice_amount:,.2f} exceeds the maximum allowed {max_allowed:,.2f} under the LC."
                ),
            )
        )
        return results

    def _check_dates(
        self, transaction: TransactionData, doc_map: dict[str, DocumentData]
    ) -> list[RuleCheckResult]:
        results = []
        latest_shipment = transaction.latest_shipment_date

        if latest_shipment:
            bol = doc_map.get("bill_of_lading")
            if bol:
                shipment_date_str = get_effective_value(
                    bol.fields, "shipment_date", "on_board_date", "date_of_shipment"
                )
                shipment_date = parse_date(shipment_date_str)
                if shipment_date:
                    status = "pass" if shipment_date <= latest_shipment else "fail"
                    results.append(
                        RuleCheckResult(
                            rule_code="SHIPMENT_DATE",
                            rule_description="Shipment date must be on or before latest shipment date",
                            rule_type="date",
                            status=status,
                            severity="major",
                            expected_value=f"On or before {latest_shipment.isoformat()}",
                            actual_value=shipment_date.isoformat(),
                            explanation=(
                                "Shipment date is within the LC latest shipment date."
                                if status == "pass"
                                else f"Shipment date {shipment_date} is after the LC latest shipment date {latest_shipment}."
                            ),
                        )
                    )

            invoice = doc_map.get("commercial_invoice")
            if invoice and transaction.issue_date:
                invoice_date_str = get_effective_value(invoice.fields, "invoice_date", "date")
                invoice_date = parse_date(invoice_date_str)
                if invoice_date:
                    status = "pass" if invoice_date >= transaction.issue_date else "fail"
                    results.append(
                        RuleCheckResult(
                            rule_code="INVOICE_DATE",
                            rule_description="Invoice date must not be before LC issue date",
                            rule_type="date",
                            status=status,
                            severity="major",
                            expected_value=f"On or after {transaction.issue_date.isoformat()}",
                            actual_value=invoice_date.isoformat(),
                            explanation=(
                                "Invoice date is valid relative to LC issue date."
                                if status == "pass"
                                else f"Invoice date {invoice_date} is before LC issue date {transaction.issue_date}."
                            ),
                        )
                    )

        if transaction.expiry_date:
            results.append(
                RuleCheckResult(
                    rule_code="LC_EXPIRY",
                    rule_description="LC expiry date check",
                    rule_type="date",
                    status="pass" if transaction.expiry_date >= date.today() else "warning",
                    severity="minor" if transaction.expiry_date >= date.today() else "major",
                    expected_value=f"Valid until {transaction.expiry_date.isoformat()}",
                    actual_value=date.today().isoformat(),
                    explanation=(
                        "LC has not yet expired."
                        if transaction.expiry_date >= date.today()
                        else f"LC expired on {transaction.expiry_date}. Documents may not be accepted."
                    ),
                )
            )

        return results

    def _check_ports(
        self, transaction: TransactionData, doc_map: dict[str, DocumentData]
    ) -> list[RuleCheckResult]:
        results = []
        bol = doc_map.get("bill_of_lading")
        if not bol:
            return results

        raw_lc_loading = transaction.port_of_loading
        raw_lc_discharge = transaction.port_of_discharge

        raw_bol_loading = get_effective_value(bol.fields, "port_of_loading", "loading_port", "place_of_receipt")
        raw_bol_discharge = get_effective_value(bol.fields, "port_of_discharge", "discharge_port", "place_of_delivery")

        if raw_lc_loading and raw_bol_loading:
            match = ports_match(raw_lc_loading, raw_bol_loading)
            results.append(
                RuleCheckResult(
                    rule_code="PORT_LOADING",
                    rule_description="Port of loading must match LC",
                    rule_type="port",
                    status="pass" if match else "fail",
                    severity="major",
                    expected_value=raw_lc_loading,
                    actual_value=raw_bol_loading,
                    explanation=(
                        "Port of loading matches the LC."
                        if match
                        else f"B/L port of loading ({raw_bol_loading}) does not match LC requirement ({raw_lc_loading})."
                    ),
                )
            )

        if raw_lc_discharge and raw_bol_discharge:
            match = ports_match(raw_lc_discharge, raw_bol_discharge)
            results.append(
                RuleCheckResult(
                    rule_code="PORT_DISCHARGE",
                    rule_description="Port of discharge must match LC",
                    rule_type="port",
                    status="pass" if match else "fail",
                    severity="major",
                    expected_value=raw_lc_discharge,
                    actual_value=raw_bol_discharge,
                    explanation=(
                        "Port of discharge matches the LC."
                        if match
                        else f"B/L port of discharge ({raw_bol_discharge}) does not match LC requirement ({raw_lc_discharge})."
                    ),
                )
            )

        return results

    def _check_quantity(self, doc_map: dict[str, DocumentData]) -> list[RuleCheckResult]:
        results = []
        invoice = doc_map.get("commercial_invoice")
        packing = doc_map.get("packing_list")
        if not invoice or not packing:
            return results

        inv_qty = get_effective_value(invoice.fields, "quantity", "total_quantity")
        pack_qty = get_effective_value(packing.fields, "quantity", "total_quantity", "total_packages")

        if inv_qty and pack_qty:
            inv_num = re.sub(r"[^\d.]", "", inv_qty)
            pack_num = re.sub(r"[^\d.]", "", pack_qty)
            try:
                match = float(inv_num) == float(pack_num)
                results.append(
                    RuleCheckResult(
                        rule_code="QUANTITY_MATCH",
                        rule_description="Invoice quantity must match packing list quantity",
                        rule_type="quantity",
                        status="pass" if match else "fail",
                        severity="major" if not match else "minor",
                        expected_value=inv_qty,
                        actual_value=pack_qty,
                        explanation=(
                            "Quantities match between invoice and packing list."
                            if match
                            else f"Quantity mismatch: invoice shows {inv_qty}, packing list shows {pack_qty}."
                        ),
                    )
                )
            except ValueError:
                pass

        return results


def compute_compliance_score(results: list[RuleCheckResult]) -> dict[str, Any]:
    total = len(results)
    passed = sum(1 for r in results if r.status == "pass")
    major = sum(1 for r in results if r.status == "fail" and r.severity == "major")
    minor = sum(1 for r in results if r.status in ("fail", "warning") and r.severity == "minor")
    missing = sum(1 for r in results if r.rule_type == "document_presence" and r.status == "fail")

    if total == 0:
        score = 100.0
    else:
        # Weight: major fail = -15, minor fail/warning = -5
        deductions = major * 15 + minor * 5
        score = max(0.0, 100.0 - deductions)

    return {
        "compliance_score": round(score, 1),
        "total_checks": total,
        "passed": passed,
        "major_discrepancies": major,
        "minor_discrepancies": minor,
        "missing_documents": missing,
    }
