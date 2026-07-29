"""Batch upload API — accepts multiple files at once, auto-classifies each.

This is stage 1-2 of the pipeline:
1. User drops all files at once (LC + supporting docs)
2. Each file is auto-classified (heuristic first, LLM fallback)
3. High-confidence → PROCESSOR_REGISTRY → extraction
4. Low-confidence → tagged unverified, needs human review
"""

import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user
from app.models import LCDocument, LCTransaction
from app.schemas import DocumentResponse
from app.services.audit_service import log_audit
from app.services.classification_service import classification_service
from app.services.processors import PROCESSOR_REGISTRY
from app.services.storage_service import storage_service
from app.workers.extraction_tasks import run_extraction

router = APIRouter(prefix="/transactions/{transaction_id}/documents", tags=["batch-upload"])

CLASSIFICATION_THRESHOLD = 0.6


@router.post("/batch", response_model=list[DocumentResponse], status_code=status.HTTP_201_CREATED)
async def batch_upload(
    transaction_id: uuid.UUID,
    files: list[UploadFile] = File(...),
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[LCDocument]:
    """Upload multiple files at once. Each is auto-classified and routed.

    High-confidence classifications go directly to extraction.
    Low-confidence files are tagged 'unverified' and need human confirmation
    before they can be included in compliance scoring.
    """
    tx = await _get_transaction(db, transaction_id, current_user.company_id)

    results: list[LCDocument] = []
    for upload_file in files:
        file_bytes = await upload_file.read()
        file_name = upload_file.filename or "document.pdf"

        # Stage 2: Auto-classify
        classification = await classification_service.classify(file_bytes, file_name)

        # Determine verification status
        if classification.confidence >= CLASSIFICATION_THRESHOLD and classification.doc_type != "unknown":
            verification_status = "verified"
            doc_type = classification.doc_type
        else:
            verification_status = "unverified"
            doc_type = classification.doc_type if classification.doc_type != "unknown" else "inspection_certificate"

        # Store file
        key = storage_service.make_key(transaction_id, doc_type, file_name)
        file_url = storage_service.upload_file(
            file_bytes, key, upload_file.content_type or "application/pdf"
        )

        doc = LCDocument(
            transaction_id=tx.id,
            document_type=doc_type,
            file_url=file_url,
            file_name=file_name,
            uploaded_by=current_user.id,
            ocr_status="pending",
            verification_status=verification_status,
            classification_confidence=classification.confidence,
            classification_source=classification.source,
        )
        db.add(doc)
        await db.flush()

        await log_audit(
            db,
            user_id=current_user.id,
            action="batch_upload",
            entity_type="document",
            entity_id=str(doc.id),
            transaction_id=tx.id,
            after_value={
                "document_type": doc_type,
                "file_name": file_name,
                "classification_confidence": classification.confidence,
                "classification_source": classification.source,
                "verification_status": verification_status,
            },
        )

        results.append(doc)

    tx.status = "processing"
    await db.commit()

    # Trigger extraction for all uploaded docs (after commit so extraction can find them)
    for doc in results:
        await run_extraction(doc.id)

    return results


@router.post("/{document_id}/confirm-type", response_model=DocumentResponse)
async def confirm_document_type(
    transaction_id: uuid.UUID,
    document_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LCDocument:
    """Human confirms an auto-classified document type.

    Changes verification_status from 'unverified' to 'human_confirmed',
    which allows the rule engine to include it in compliance scoring.
    """
    await _get_transaction(db, transaction_id, current_user.company_id)
    doc = await _get_document(db, document_id, transaction_id)

    doc.verification_status = "human_confirmed"
    await log_audit(
        db,
        user_id=current_user.id,
        action="confirm_type",
        entity_type="document",
        entity_id=str(doc.id),
        transaction_id=transaction_id,
        after_value={
            "document_type": doc.document_type,
            "verification_status": "human_confirmed",
        },
    )

    return doc


async def _get_transaction(
    db: AsyncSession, transaction_id: uuid.UUID, company_id: uuid.UUID
) -> LCTransaction:
    result = await db.execute(
        select(LCTransaction).where(
            LCTransaction.id == transaction_id,
            LCTransaction.company_id == company_id,
        )
    )
    tx = result.scalar_one_or_none()
    if tx is None:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx


async def _get_document(
    db: AsyncSession, document_id: uuid.UUID, transaction_id: uuid.UUID
) -> LCDocument:
    result = await db.execute(
        select(LCDocument).where(
            LCDocument.id == document_id,
            LCDocument.transaction_id == transaction_id,
        )
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc
