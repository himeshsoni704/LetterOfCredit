import json
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user
from app.models import ComplianceReport, ExtractedField, LCDocument, LCTransaction, ValidationResult, ValidationRule
from app.schemas import ComplianceReportResponse, MessageResponse, ValidationResultResponse
from app.services.audit_service import log_audit
from app.services.report_service import report_service
from app.services.rule_engine import DocumentData, RuleEngine, TransactionData, compute_compliance_score

router = APIRouter(prefix="/transactions/{transaction_id}", tags=["validation"])


@router.post("/validate", response_model=ComplianceReportResponse)
async def run_validation(
    transaction_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ComplianceReportResponse:
    tx = await _get_transaction(db, transaction_id, current_user.company_id)

    # Load documents with fields
    docs_result = await db.execute(
        select(LCDocument)
        .options(selectinload(LCDocument.extracted_fields))
        .where(LCDocument.transaction_id == transaction_id)
    )
    documents = list(docs_result.scalars().all())

    transaction_data = TransactionData(
        lc_reference_number=tx.lc_reference_number,
        beneficiary=tx.beneficiary,
        applicant=tx.applicant,
        currency=tx.currency,
        amount=tx.amount,
        issue_date=tx.issue_date,
        expiry_date=tx.expiry_date,
        latest_shipment_date=tx.latest_shipment_date,
        port_of_loading=tx.port_of_loading,
        port_of_discharge=tx.port_of_discharge,
        required_documents=json.loads(tx.required_documents) if tx.required_documents and tx.required_documents.startswith("[") else [],
    )

    doc_data_list = []
    excluded_docs = []
    for doc in documents:
        # Hard rule: unverified docs are excluded from compliance scoring
        if doc.verification_status == "unverified":
            excluded_docs.append({
                "id": str(doc.id),
                "file_name": doc.file_name,
                "document_type": doc.document_type,
                "reason": "unverified_type",
            })
            continue
        fields = {}
        for f in doc.extracted_fields:
            fields[f.field_name] = f.corrected_value or f.field_value or ""
        doc_data_list.append(DocumentData(document_type=doc.document_type, fields=fields))

    engine = RuleEngine()
    check_results = engine.run_all_checks(transaction_data, doc_data_list)
    score_data = compute_compliance_score(check_results)

    # Ensure validation rules exist
    await _seed_rules(db)

    # Clear previous results
    old_results = await db.execute(
        select(ValidationResult).where(ValidationResult.transaction_id == transaction_id)
    )
    for old in old_results.scalars().all():
        await db.delete(old)

    validation_responses = []
    for check in check_results:
        rule_result = await db.execute(select(ValidationRule).where(ValidationRule.rule_code == check.rule_code))
        rule = rule_result.scalar_one_or_none()
        if rule is None:
            rule = ValidationRule(
                rule_code=check.rule_code,
                rule_description=check.rule_description,
                rule_type=check.rule_type,
                severity_default=check.severity,
            )
            db.add(rule)
            await db.flush()

        vr = ValidationResult(
            transaction_id=transaction_id,
            rule_id=rule.id,
            status=check.status,
            expected_value=check.expected_value,
            actual_value=check.actual_value,
            severity=check.severity,
            explanation=check.explanation,
        )
        db.add(vr)
        await db.flush()
        validation_responses.append(
            ValidationResultResponse(
                id=vr.id,
                transaction_id=vr.transaction_id,
                rule_id=vr.rule_id,
                status=vr.status,
                expected_value=vr.expected_value,
                actual_value=vr.actual_value,
                severity=vr.severity,
                explanation=vr.explanation,
                created_at=vr.created_at,
                rule_code=check.rule_code,
                rule_description=check.rule_description,
            )
        )

    missing_docs = [r.actual_value for r in check_results if r.rule_type == "document_presence" and r.status == "fail"]
    report = ComplianceReport(
        transaction_id=transaction_id,
        compliance_score=score_data["compliance_score"],
        total_checks=score_data["total_checks"],
        passed=score_data["passed"],
        major_discrepancies=score_data["major_discrepancies"],
        minor_discrepancies=score_data["minor_discrepancies"],
        missing_documents=json.dumps(missing_docs) if missing_docs else None,
    )
    db.add(report)
    tx.status = "completed"
    await db.flush()  # populate report.id / report.generated_at before log_audit uses them

    await log_audit(
        db,
        user_id=current_user.id,
        action="validate",
        entity_type="compliance_report",
        entity_id=str(report.id),
        transaction_id=transaction_id,
        after_value=score_data,
    )
    await db.commit()
    await db.refresh(report)

    return ComplianceReportResponse(
        id=report.id,
        transaction_id=report.transaction_id,
        compliance_score=report.compliance_score,
        total_checks=report.total_checks,
        passed=report.passed,
        major_discrepancies=report.major_discrepancies,
        minor_discrepancies=report.minor_discrepancies,
        missing_documents=report.missing_documents,
        generated_at=report.generated_at,
        pdf_url=report.pdf_url,
        validation_results=validation_responses,
        excluded_documents=excluded_docs,
    )


@router.get("/report", response_model=ComplianceReportResponse)
async def get_report(
    transaction_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ComplianceReportResponse:
    await _get_transaction(db, transaction_id, current_user.company_id)

    report_result = await db.execute(
        select(ComplianceReport)
        .where(ComplianceReport.transaction_id == transaction_id)
        .order_by(ComplianceReport.generated_at.desc())
        .limit(1)
    )
    report = report_result.scalar_one_or_none()
    if report is None:
        raise HTTPException(status_code=404, detail="No compliance report found. Run validation first.")

    vr_result = await db.execute(
        select(ValidationResult, ValidationRule)
        .join(ValidationRule, ValidationResult.rule_id == ValidationRule.id)
        .where(ValidationResult.transaction_id == transaction_id)
        .order_by(ValidationResult.created_at)
    )
    validation_results = []
    for vr, rule in vr_result.all():
        validation_results.append(
            ValidationResultResponse(
                id=vr.id,
                transaction_id=vr.transaction_id,
                rule_id=vr.rule_id,
                status=vr.status,
                expected_value=vr.expected_value,
                actual_value=vr.actual_value,
                severity=vr.severity,
                explanation=vr.explanation,
                created_at=vr.created_at,
                rule_code=rule.rule_code,
                rule_description=rule.rule_description,
            )
        )

    # Load documents of this transaction to find excluded ones
    docs_result = await db.execute(
        select(LCDocument).where(LCDocument.transaction_id == transaction_id)
    )
    excluded_docs = [
        {
            "id": str(doc.id),
            "file_name": doc.file_name,
            "document_type": doc.document_type,
            "reason": "unverified_type",
        }
        for doc in docs_result.scalars().all()
        if doc.verification_status == "unverified"
    ]

    return ComplianceReportResponse(
        id=report.id,
        transaction_id=report.transaction_id,
        compliance_score=report.compliance_score,
        total_checks=report.total_checks,
        passed=report.passed,
        major_discrepancies=report.major_discrepancies,
        minor_discrepancies=report.minor_discrepancies,
        missing_documents=report.missing_documents,
        generated_at=report.generated_at,
        pdf_url=report.pdf_url,
        validation_results=validation_results,
        excluded_documents=excluded_docs,
    )


@router.post("/report/pdf", response_model=MessageResponse)
async def export_pdf(
    transaction_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    tx = await _get_transaction(db, transaction_id, current_user.company_id)

    report_result = await db.execute(
        select(ComplianceReport)
        .where(ComplianceReport.transaction_id == transaction_id)
        .order_by(ComplianceReport.generated_at.desc())
        .limit(1)
    )
    report = report_result.scalar_one_or_none()
    if report is None:
        raise HTTPException(status_code=404, detail="No compliance report found")

    vr_result = await db.execute(
        select(ValidationResult, ValidationRule)
        .join(ValidationRule, ValidationResult.rule_id == ValidationRule.id)
        .where(ValidationResult.transaction_id == transaction_id)
    )
    from app.services.rule_engine import RuleCheckResult

    check_results = [
        RuleCheckResult(
            rule_code=rule.rule_code,
            rule_description=rule.rule_description,
            rule_type=rule.rule_type,
            status=vr.status,
            severity=vr.severity,
            expected_value=vr.expected_value,
            actual_value=vr.actual_value,
            explanation=vr.explanation,
        )
        for vr, rule in vr_result.all()
    ]

    score_data = {
        "compliance_score": report.compliance_score,
        "total_checks": report.total_checks,
        "passed": report.passed,
        "major_discrepancies": report.major_discrepancies,
        "minor_discrepancies": report.minor_discrepancies,
    }

    pdf_url = report_service.generate_pdf(
        transaction_id=transaction_id,
        lc_reference=tx.lc_reference_number,
        beneficiary=tx.beneficiary,
        applicant=tx.applicant,
        score_data=score_data,
        results=check_results,
    )
    report.pdf_url = pdf_url

    return MessageResponse(message=pdf_url)


async def _get_transaction(db: AsyncSession, transaction_id: uuid.UUID, company_id: uuid.UUID) -> LCTransaction:
    result = await db.execute(
        select(LCTransaction).where(LCTransaction.id == transaction_id, LCTransaction.company_id == company_id)
    )
    tx = result.scalar_one_or_none()
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx


async def _seed_rules(db: AsyncSession) -> None:
    default_rules = [
        ("DOC_PRESENCE", "Required document presence check", "document_presence", "major"),
        ("AMOUNT_MATCH", "Invoice amount vs LC amount", "amount", "major"),
        ("SHIPMENT_DATE", "Shipment date validity", "date", "major"),
        ("INVOICE_DATE", "Invoice date vs LC issue date", "date", "major"),
        ("LC_EXPIRY", "LC expiry check", "date", "minor"),
        ("PORT_LOADING", "Port of loading match", "port", "major"),
        ("PORT_DISCHARGE", "Port of discharge match", "port", "major"),
        ("QUANTITY_MATCH", "Quantity match across documents", "quantity", "major"),
    ]
    for code, desc, rtype, sev in default_rules:
        existing = await db.execute(select(ValidationRule).where(ValidationRule.rule_code == code))
        if existing.scalar_one_or_none() is None:
            db.add(ValidationRule(rule_code=code, rule_description=desc, rule_type=rtype, severity_default=sev))
