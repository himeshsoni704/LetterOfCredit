import json
import logging
from typing import Any, List, Tuple

from sqlalchemy import Column, String, Text, Integer, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import declarative_base

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()
Base = declarative_base()

# ---------------------------------------------------------------------------
# Simple DB model – stores a checklist per document type
# ---------------------------------------------------------------------------
class DocumentChecklistCache(Base):
    __tablename__ = "document_checklist_cache"
    id = Column(String, primary_key=True)  # UUID string (simple placeholder)
    doc_type = Column(String, unique=True, nullable=False)
    checklist = Column(Text, nullable=False)  # JSON array stored as text
    status = Column(String, default="pending_review")

# ---------------------------------------------------------------------------
# Simplified service – no external LLM, no real web search.
# ---------------------------------------------------------------------------
class SimpleUnstructuredDocService:
    """Very plain‑language implementation.

    1. **get_or_create_checklist** – Look for a cached checklist in the DB.
       If missing, we create a static placeholder checklist and store it.
    2. **synthesize_checklist** – Returns a hard‑coded list of generic fields.
    3. **evaluate_document** – Returns a dummy assessment without calling any LLM.
    4. **process_document** – Orchestrates the steps and returns a simple dict.
    """

    def __init__(self) -> None:
        # No external services (LLM, search) are used here.
        pass

    async def get_or_create_checklist(
        self, doc_type: str, session: AsyncSession
    ) -> Tuple[List[str], str]:
        """Return (checklist, status).

        * If the doc_type exists in the DB we return the stored list.
        * Otherwise we call :meth:`synthesize_checklist`, store the result
          with status ``pending_review`` and return it.
        """
        stmt = select(DocumentChecklistCache).where(DocumentChecklistCache.doc_type == doc_type)
        result = await session.execute(stmt)
        entry = result.scalar_one_or_none()
        if entry:
            logger.info("Cache hit for %s", doc_type)
            return json.loads(entry.checklist), entry.status

        logger.info("Cache miss for %s – creating placeholder checklist", doc_type)
        checklist = self.synthesize_checklist(doc_type)
        new_entry = DocumentChecklistCache(
            id="placeholder",  # real code would use uuid4()
            doc_type=doc_type,
            checklist=json.dumps(checklist),
            status="pending_review",
        )
        session.add(new_entry)
        await session.commit()
        return checklist, "pending_review"

    def synthesize_checklist(self, doc_type: str) -> List[str]:
        """Return a generic static checklist.

        In a real system this would query the web and use an LLM.
        Here we just provide a sensible default for any document type.
        """
        return [
            "issuing body name",
            "certificate number",
            "date of issue",
            "reference to shipment",
            "description of goods",
            "signature / stamp",
        ]

    def evaluate_document(
        self, document_text: str, checklist: List[str], lc_clause: str
    ) -> dict:
        """Return a dummy assessment.

        The function pretends every checklist item is present and marks the LC clause
        as ``pass``. This keeps the pipeline functional without external calls.
        """
        items = []
        for field in checklist:
            items.append({"item": field, "status": "pass", "evidence": "found in text"})
        return {
            "overall_confidence": 1.0,
            "checklist_items": items,
            "lc_clause_satisfied": "pass",
            "lc_clause_evidence": "clause satisfied",
        }

    async def process_document(
        self, document_text: str, doc_type: str, lc_clause: str, session: AsyncSession
    ) -> dict:
        """High‑level orchestrator used by the batch upload pipeline.

        Returns a small dict that the rest of the system can consume.
        """
        checklist, status = await self.get_or_create_checklist(doc_type, session)
        assessment = self.evaluate_document(document_text, checklist, lc_clause)
        return {
            "doc_type": doc_type,
            "method": "simple_placeholder",
            "status": "needs_human_confirmation" if status == "pending_review" else "reviewed",
            "checklist_status": status,
            "assessment": assessment,
        }

# Export a singleton instance for easy import elsewhere
unstructured_doc_service = SimpleUnstructuredDocService()
