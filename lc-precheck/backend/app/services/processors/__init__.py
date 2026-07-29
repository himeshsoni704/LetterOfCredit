"""Document processor plugin architecture.

Each known document type is a plugin implementing the DocumentProcessor ABC.
The PROCESSOR_REGISTRY maps doc_type strings to processor instances.
Classifier step does PROCESSOR_REGISTRY.get(doc_type) — if it hits, the file
goes through the deterministic, auditable path. If it misses, the lookup agent
takes over and everything gets tagged unverified.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from app.services.rule_engine import RuleCheckResult


@dataclass
class ProcessorResult:
    """Result of a document processor extraction."""
    fields: list[dict[str, Any]]
    doc_type: str
    confidence: float = 1.0


class DocumentProcessor(ABC):
    """Abstract base class for per-document-type processors."""

    doc_type: str
    extraction_schema: dict[str, Any]
    required_fields: list[str]

    @abstractmethod
    async def extract(self, file_bytes: bytes, file_name: str) -> list[dict[str, Any]]:
        """Extract structured fields from raw file bytes. Returns list of field dicts."""
        ...

    @abstractmethod
    def validate(
        self, extracted: dict[str, str], lc_requirements: dict[str, Any]
    ) -> list[RuleCheckResult]:
        """Run deterministic cross-checks against LC requirements.
        Returns pass/fail/warning results. NO LLM calls allowed here."""
        ...


# Registry — populated by individual processor modules below
PROCESSOR_REGISTRY: dict[str, DocumentProcessor] = {}


def register_processor(processor: DocumentProcessor) -> DocumentProcessor:
    """Register a processor instance in the global registry."""
    PROCESSOR_REGISTRY[processor.doc_type] = processor
    return processor


# Import processor modules to trigger registration
def _load_processors() -> None:
    from app.services.processors import (  # noqa: F401
        invoice_processor,
        bill_of_lading_processor,
        packing_list_processor,
        insurance_processor,
        certificate_of_origin_processor,
        lc_processor,
    )


_load_processors()
