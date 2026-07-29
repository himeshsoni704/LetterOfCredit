import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user
from app.models import ExtractedField, LCDocument, LCTransaction
from app.schemas import DocumentResponse, DocumentType, MessageResponse
from app.services.audit_service import log_audit
from app.services.storage_service import storage_service
from app.workers.extraction_tasks import run_extraction

router = APIRouter(prefix="/transactions/{transaction_id}/documents", tags=["documents"])


@router.post("", response_model=DocumentResponse, status_code=status.HTTP_201_CREATED)
async def upload_document(
    transaction_id: uuid.UUID,
    document_type: DocumentType = Form(...),
    file: UploadFile = File(...),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LCDocument:
    tx = await _get_transaction(db, transaction_id, current_user.company_id)

    file_bytes = await file.read()
    key = storage_service.make_key(transaction_id, document_type.value, file.filename or "document.pdf")
    file_url = storage_service.upload_file(file_bytes, key, file.content_type or "application/pdf")

    doc = LCDocument(
        transaction_id=tx.id,
        document_type=document_type.value,
        file_url=file_url,
        file_name=file.filename or "document.pdf",
        uploaded_by=current_user.id,
        ocr_status="pending",
    )
    db.add(doc)
    await db.flush()

    tx.status = "processing"
    await log_audit(
        db,
        user_id=current_user.id,
        action="upload",
        entity_type="document",
        entity_id=str(doc.id),
        transaction_id=tx.id,
        after_value={"document_type": document_type.value, "file_name": doc.file_name},
    )
    await db.commit()

    # Trigger async extraction
    await run_extraction(doc.id)

    return doc


@router.get("", response_model=list[DocumentResponse])
async def list_documents(
    transaction_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[LCDocument]:
    await _get_transaction(db, transaction_id, current_user.company_id)
    result = await db.execute(
        select(LCDocument).where(LCDocument.transaction_id == transaction_id).order_by(LCDocument.uploaded_at)
    )
    return list(result.scalars().all())


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    transaction_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LCDocument:
    await _get_transaction(db, transaction_id, current_user.company_id)
    doc = await _get_document(db, document_id, transaction_id)
    return doc


@router.delete("/{document_id}", response_model=MessageResponse)
async def delete_document(
    transaction_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    await _get_transaction(db, transaction_id, current_user.company_id)
    doc = await _get_document(db, document_id, transaction_id)
    await db.delete(doc)
    return MessageResponse(message="Document deleted")


async def _get_transaction(db: AsyncSession, transaction_id: uuid.UUID, company_id: uuid.UUID) -> LCTransaction:
    result = await db.execute(
        select(LCTransaction).where(LCTransaction.id == transaction_id, LCTransaction.company_id == company_id)
    )
    tx = result.scalar_one_or_none()
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx


async def _get_document(db: AsyncSession, document_id: uuid.UUID, transaction_id: uuid.UUID) -> LCDocument:
    result = await db.execute(
        select(LCDocument).where(LCDocument.id == document_id, LCDocument.transaction_id == transaction_id)
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc
