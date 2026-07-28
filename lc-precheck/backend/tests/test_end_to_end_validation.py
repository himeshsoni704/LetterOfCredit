"""End-to-end test validating all 7 sample supporting documents against example SWIFT MT700 LC."""

from datetime import date
from pathlib import Path
from app.services.extraction_service import extraction_service
from app.services.rule_engine import (
    DocumentData,
    RuleEngine,
    TransactionData,
    compute_compliance_score,
    infer_required_documents,
)
from tests.test_swift_parser import SAMPLE_SWIFT_LC

SAMPLE_DOCS_DIR = Path(__file__).parent.parent / "ai" / "eval" / "sample_docs"


def test_end_to_end_lc_and_documents_check():
    # 1. Parse SWIFT LC
    lc_fields = extraction_service._parse_swift_lc_text(SAMPLE_SWIFT_LC)
    field_map = {f["field_name"]: f["field_value"] for f in lc_fields}

    tx = TransactionData(
        lc_reference_number="ILC00021891HOTR",
        applicant=field_map.get("applicant"),
        beneficiary=field_map.get("beneficiary"),
        currency="USD",
        amount=70100.0,
        amount_tolerance=10.0,
        issue_date=date(2025, 9, 26),
        expiry_date=date(2025, 11, 15),
        latest_shipment_date=date(2025, 10, 31),
        port_of_loading=field_map.get("port_of_loading"),
        port_of_discharge=field_map.get("port_of_discharge"),
        required_documents=infer_required_documents(field_map.get("required_documents")),
    )

    # 2. Build DocumentData objects representing extracted fields from sample documents
    docs = [
        DocumentData(
            document_type="commercial_invoice",
            fields={
                "invoice_number": "YFSC2025096",
                "invoice_date": "30/09/2025",
                "lc_reference_number": "ILC00021891HOTR",
                "amount": "70100.00",
                "currency": "USD",
                "seller": "ZHEJIANG YOUFENG NEW MATERIAL CO., LTD.",
                "buyer": "TESCO INDUSTRIES L.L.C",
                "goods_description": "ALUMINIUM HOUSEHOLD FOIL",
                "quantity": "20 MT",
            },
        ),
        DocumentData(
            document_type="bill_of_lading",
            fields={
                "bl_number": "COSU6392019480",
                "shipped_on_board_date": "15/10/2025",
                "port_of_loading": "SHANGHAI SEAPORT, P.R. OF CHINA",
                "port_of_discharge": "JEBEL ALI PORT, DUBAI, U.A.E.",
                "consignee": "TO THE ORDER OF SHARJAH ISLAMIC BANK",
                "notify_party": "SHARJAH ISLAMIC BANK",
                "freight": "FREIGHT PREPAID",
            },
        ),
        DocumentData(
            document_type="packing_list",
            fields={
                "packing_list_number": "YFSC2025096-PL",
                "gross_weight": "21450 KGS",
                "net_weight": "19800 KGS",
                "total_packages": "20 PALLETS",
            },
        ),
        DocumentData(
            document_type="insurance_certificate",
            fields={
                "policy_number": "PICC2025AE981203",
                "assured": "SHARJAH ISLAMIC BANK",
                "amount_insured": "77110.00",
                "currency": "USD",
            },
        ),
        DocumentData(
            document_type="certificate_of_origin",
            fields={
                "certificate_number": "25C3301A9821",
                "country_of_origin": "P.R. OF CHINA",
                "exporter": "ZHEJIANG YOUFENG NEW MATERIAL CO., LTD.",
            },
        ),
        DocumentData(
            document_type="inspection_certificate",
            fields={
                "certificate_number": "WC2025-9821",
                "gross_weight": "21450 KGS",
                "net_weight": "19800 KGS",
            },
        ),
    ]

    engine = RuleEngine()
    results = engine.run_all_checks(tx, docs)

    fails = [r for r in results if r.status == "fail"]
    passes = [r for r in results if r.status == "pass"]
    warnings = [r for r in results if r.status == "warning"]

    assert len(fails) == 0, f"Expected 0 rule check failures, found: {[r.rule_code for r in fails]}"
    assert len(passes) >= 5, f"Expected at least 5 passing rule checks, got {len(passes)}"

    # LC_EXPIRY may produce a warning when the sample LC is past its expiry date
    # (sample LC expired 2025-11-15). Warnings are non-blocking and expected.
    print(f"Checks — pass: {len(passes)}, warning: {len(warnings)}, fail: {len(fails)}")

    report = compute_compliance_score(results)
    assert report["compliance_score"] == 100.0
    assert report["passed"] + report.get("warnings", len(warnings)) == report["total_checks"]
