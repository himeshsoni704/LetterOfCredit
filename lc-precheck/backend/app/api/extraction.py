import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user
from app.models import ExtractedField, LCDocument, LCTransaction
from app.schemas import (
    ExtractionStatusResponse,
    ExtractedFieldResponse,
    FieldCorrectionBatch,
    MessageResponse,
)
from app.services.audit_service import log_audit

router = APIRouter(tags=["extraction"])


@router.get(
    "/transactions/{transaction_id}/documents/{document_id}/extraction",
    response_model=ExtractionStatusResponse,
)
async def get_extraction_status(
    transaction_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ExtractionStatusResponse:
    await _verify_access(db, transaction_id, document_id, current_user.company_id)
    result = await db.execute(
        select(LCDocument)
        .options(selectinload(LCDocument.extracted_fields))
        .where(LCDocument.id == document_id)
    )
    doc = result.scalar_one()
    return ExtractionStatusResponse(
        document_id=doc.id,
        ocr_status=doc.ocr_status,
        fields=doc.extracted_fields,
    )


@router.get(
    "/transactions/{transaction_id}/documents/{document_id}/fields",
    response_model=list[ExtractedFieldResponse],
)
async def list_fields(
    transaction_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ExtractedField]:
    await _verify_access(db, transaction_id, document_id, current_user.company_id)
    result = await db.execute(select(ExtractedField).where(ExtractedField.document_id == document_id))
    return list(result.scalars().all())


@router.post(
    "/transactions/{transaction_id}/documents/{document_id}/fields/correct",
    response_model=MessageResponse,
)
async def correct_fields(
    transaction_id: uuid.UUID,
    document_id: uuid.UUID,
    payload: FieldCorrectionBatch,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await _verify_access(db, transaction_id, document_id, current_user.company_id)

    for correction in payload.corrections:
        result = await db.execute(
            select(ExtractedField).where(
                ExtractedField.id == correction.field_id,
                ExtractedField.document_id == document_id,
            )
        )
        field = result.scalar_one_or_none()
        if field is None:
            raise HTTPException(status_code=404, detail=f"Field {correction.field_id} not found")

        before = field.field_value
        field.corrected_value = correction.corrected_value
        field.verified_by_user = correction.verified

        await log_audit(
            db,
            user_id=current_user.id,
            action="field_correction",
            entity_type="extracted_field",
            entity_id=str(field.id),
            transaction_id=transaction_id,
            before_value={"field_value": before},
            after_value={"corrected_value": correction.corrected_value},
        )

    # Update transaction status if LC doc reviewed
    doc_result = await db.execute(select(LCDocument).where(LCDocument.id == document_id))
    doc = doc_result.scalar_one()
    if doc.document_type == "lc":
        tx_result = await db.execute(select(LCTransaction).where(LCTransaction.id == transaction_id))
        tx = tx_result.scalar_one()
        tx.status = "reviewed"
        await _sync_lc_fields_to_transaction(db, tx, document_id)

    return MessageResponse(message="Fields updated")


async def _sync_lc_fields_to_transaction(db: AsyncSession, tx: LCTransaction, document_id: uuid.UUID) -> None:
    result = await db.execute(select(ExtractedField).where(ExtractedField.document_id == document_id))
    fields = result.scalars().all()
    field_map = {f.field_name: (f.corrected_value or f.field_value) for f in fields}

    from datetime import datetime

    def parse_date(val: str | None):
        if not val:
            return None
        for fmt in ["%Y %b %d", "%Y-%m-%d", "%d/%m/%Y"]:
            try:
                return datetime.strptime(val.strip(), fmt).date()
            except ValueError:
                continue
        return None

    tx.lc_reference_number = field_map.get("lc_reference_number") or tx.lc_reference_number
    tx.beneficiary = field_map.get("beneficiary") or tx.beneficiary
    tx.applicant = field_map.get("applicant") or tx.applicant
    tx.currency = field_map.get("currency") or tx.currency
    if field_map.get("amount"):
        try:
            tx.amount = float(str(field_map["amount"]).replace(",", ""))
        except ValueError:
            pass
    tx.issue_date = parse_date(field_map.get("issue_date")) or tx.issue_date
    tx.expiry_date = parse_date(field_map.get("expiry_date")) or tx.expiry_date
    tx.latest_shipment_date = parse_date(field_map.get("latest_shipment_date")) or tx.latest_shipment_date
    tx.port_of_loading = field_map.get("port_of_loading") or tx.port_of_loading
    tx.port_of_discharge = field_map.get("port_of_discharge") or tx.port_of_discharge
    if field_map.get("required_documents"):
        tx.required_documents = field_map["required_documents"]


async def _verify_access(
    db: AsyncSession, transaction_id: uuid.UUID, document_id: uuid.UUID, company_id: uuid.UUID
) -> None:
    result = await db.execute(
        select(LCTransaction).where(LCTransaction.id == transaction_id, LCTransaction.company_id == company_id)
    )
    if result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Transaction not found")

    doc_result = await db.execute(
        select(LCDocument).where(LCDocument.id == document_id, LCDocument.transaction_id == transaction_id)
    )
    if doc_result.scalar_one_or_none() is None:
        raise HTTPException(status_code=404, detail="Document not found")
