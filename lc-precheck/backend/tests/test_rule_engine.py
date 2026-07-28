"""Unit tests for the deterministic rule engine."""

from datetime import date

from app.services.rule_engine import DocumentData, RuleEngine, TransactionData, compute_compliance_score


def test_amount_within_tolerance():
    engine = RuleEngine()
    tx = TransactionData(currency="USD", amount=70100.0, required_documents=["commercial_invoice"])
    docs = [
        DocumentData(document_type="commercial_invoice", fields={"amount": "68000", "currency": "USD"}),
    ]
    results = engine.run_all_checks(tx, docs)
    amount_checks = [r for r in results if r.rule_code == "AMOUNT_MATCH"]
    assert len(amount_checks) == 1
    assert amount_checks[0].status == "pass"


def test_amount_exceeds_tolerance():
    engine = RuleEngine()
    tx = TransactionData(currency="USD", amount=70100.0, required_documents=["commercial_invoice"])
    docs = [
        DocumentData(document_type="commercial_invoice", fields={"amount": "85000", "currency": "USD"}),
    ]
    results = engine.run_all_checks(tx, docs)
    amount_checks = [r for r in results if r.rule_code == "AMOUNT_MATCH"]
    assert amount_checks[0].status == "fail"


def test_missing_document_detection():
    engine = RuleEngine()
    tx = TransactionData(required_documents=["commercial_invoice", "bill_of_lading"])
    docs = [DocumentData(document_type="commercial_invoice", fields={})]
    results = engine.run_all_checks(tx, docs)
    doc_checks = [r for r in results if r.rule_type == "document_presence"]
    assert any(r.status == "fail" and "bill_of_lading" in r.expected_value for r in doc_checks)


def test_shipment_date_after_latest():
    engine = RuleEngine()
    tx = TransactionData(
        latest_shipment_date=date(2025, 10, 31),
        required_documents=["bill_of_lading"],
    )
    docs = [
        DocumentData(
            document_type="bill_of_lading",
            fields={"shipment_date": "2025-11-05", "port_of_loading": "SHANGHAI", "port_of_discharge": "JEBEL ALI"},
        ),
    ]
    results = engine.run_all_checks(tx, docs)
    date_checks = [r for r in results if r.rule_code == "SHIPMENT_DATE"]
    assert len(date_checks) == 1
    assert date_checks[0].status == "fail"


def test_port_matching():
    engine = RuleEngine()
    tx = TransactionData(
        port_of_loading="SHANGHAI SEAPORT, P.R. OF CHINA",
        port_of_discharge="JEBEL ALI PORT, DUBAI, U.A.E.",
        required_documents=["bill_of_lading"],
    )
    docs = [
        DocumentData(
            document_type="bill_of_lading",
            fields={
                "port_of_loading": "SHANGHAI SEAPORT CHINA",
                "port_of_discharge": "JEBEL ALI PORT DUBAI UAE",
            },
        ),
    ]
    results = engine.run_all_checks(tx, docs)
    port_checks = [r for r in results if r.rule_code in ("PORT_LOADING", "PORT_DISCHARGE")]
    assert all(r.status == "pass" for r in port_checks)


def test_compliance_score():
    from app.services.rule_engine import RuleCheckResult

    results = [
        RuleCheckResult("A", "Test", "amount", "pass", "major", None, None, "ok"),
        RuleCheckResult("B", "Test", "date", "fail", "major", None, None, "bad"),
    ]
    score = compute_compliance_score(results)
    assert score["compliance_score"] == 85.0
    assert score["major_discrepancies"] == 1
