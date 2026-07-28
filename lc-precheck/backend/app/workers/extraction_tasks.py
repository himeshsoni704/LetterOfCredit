import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import AsyncSessionLocal
from app.models import ExtractedField, LCDocument, LCTransaction
from app.services.extraction_service import extraction_service
from app.services.storage_service import storage_service


async def run_extraction(document_id: uuid.UUID) -> None:
    """Run extraction for a document. Called inline (MVP) or via Celery worker."""
    async with AsyncSessionLocal() as db:
        try:
            result = await db.execute(select(LCDocument).where(LCDocument.id == document_id))
            doc = result.scalar_one_or_none()
            if doc is None:
                return

            doc.ocr_status = "processing"
            await db.commit()

            file_bytes = storage_service.download_file(doc.file_url)
            extracted = await extraction_service.extract_document(
                file_bytes, doc.document_type, doc.file_name
            )

            for field_data in extracted:
                ef = ExtractedField(
                    document_id=doc.id,
                    field_name=field_data["field_name"],
                    field_value=field_data.get("field_value"),
                    confidence_score=field_data.get("confidence_score"),
                    raw_text_snippet=field_data.get("raw_text_snippet"),
                    page_number=field_data.get("page_number"),
                )
                db.add(ef)

            doc.ocr_status = "done"

            # Sync LC fields to transaction immediately
            if doc.document_type == "lc":
                tx_result = await db.execute(
                    select(LCTransaction).where(LCTransaction.id == doc.transaction_id)
                )
                tx = tx_result.scalar_one_or_none()
                if tx:
                    await _sync_tx_from_fields(db, tx, extracted)

            await db.commit()
        except Exception:
            await db.rollback()
            result = await db.execute(select(LCDocument).where(LCDocument.id == document_id))
            doc = result.scalar_one_or_none()
            if doc:
                doc.ocr_status = "failed"
                await db.commit()
            raise


async def _sync_tx_from_fields(db: AsyncSession, tx: LCTransaction, fields: list[dict]) -> None:
    from app.services.rule_engine import normalize_amount, parse_date

    field_map = {f["field_name"]: f.get("field_value") for f in fields}

    tx.lc_reference_number = field_map.get("lc_reference_number") or tx.lc_reference_number
    tx.beneficiary = field_map.get("beneficiary") or tx.beneficiary
    tx.applicant = field_map.get("applicant") or tx.applicant
    tx.currency = field_map.get("currency") or tx.currency
    if field_map.get("amount"):
        tx.amount = normalize_amount(field_map["amount"]) or tx.amount
    if field_map.get("amount_tolerance"):
        try:
            tx.amount_tolerance = float(str(field_map["amount_tolerance"]))
        except ValueError:
            pass
    tx.issue_date = parse_date(field_map.get("issue_date")) or tx.issue_date
    tx.expiry_date = parse_date(field_map.get("expiry_date")) or tx.expiry_date
    tx.latest_shipment_date = parse_date(field_map.get("latest_shipment_date")) or tx.latest_shipment_date
    tx.port_of_loading = field_map.get("port_of_loading") or tx.port_of_loading
    tx.port_of_discharge = field_map.get("port_of_discharge") or tx.port_of_discharge
    if field_map.get("required_documents"):
        tx.required_documents = field_map["required_documents"]
