"""Document extraction service — Claude vision primary, Tesseract fallback."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Field schemas per document type
LC_FIELDS = [
    "lc_reference_number",
    "beneficiary",
    "applicant",
    "currency",
    "amount",
    "issue_date",
    "expiry_date",
    "latest_shipment_date",
    "port_of_loading",
    "port_of_discharge",
    "required_documents",
    "goods_description",
    "partial_shipments",
    "transhipment",
    "amount_tolerance",
]

INVOICE_FIELDS = [
    "invoice_number",
    "invoice_date",
    "seller",
    "buyer",
    "amount",
    "currency",
    "quantity",
    "unit",
    "goods_description",
    "port_of_loading",
    "port_of_discharge",
]

PACKING_LIST_FIELDS = [
    "packing_list_number",
    "date",
    "quantity",
    "total_packages",
    "gross_weight",
    "net_weight",
    "goods_description",
]

BOL_FIELDS = [
    "bl_number",
    "shipment_date",
    "on_board_date",
    "port_of_loading",
    "port_of_discharge",
    "shipper",
    "consignee",
    "notify_party",
    "vessel_name",
    "container_numbers",
    "quantity",
    "goods_description",
]

INSURANCE_FIELDS = [
    "policy_number",
    "insured_amount",
    "currency",
    "insured_party",
    "coverage_type",
    "issue_date",
]

DOCUMENT_FIELD_MAP = {
    "lc": LC_FIELDS,
    "commercial_invoice": INVOICE_FIELDS,
    "packing_list": PACKING_LIST_FIELDS,
    "bill_of_lading": BOL_FIELDS,
    "insurance_certificate": INSURANCE_FIELDS,
}


def _load_prompt(document_type: str) -> str:
    prompt_path = Path(__file__).resolve().parents[3] / "ai" / "prompts" / f"{document_type}.txt"
    if prompt_path.exists():
        return prompt_path.read_text()
    return f"Extract all relevant fields from this {document_type.replace('_', ' ')} document."


def _load_schema(document_type: str) -> dict[str, Any]:
    schema_path = Path(__file__).resolve().parents[3] / "ai" / "schemas" / f"{document_type}.json"
    if schema_path.exists():
        return json.loads(schema_path.read_text())
    fields = DOCUMENT_FIELD_MAP.get(document_type, [])
    return {
        "type": "object",
        "properties": {
            f: {"type": "object", "properties": {"value": {"type": "string"}, "confidence": {"type": "number"}, "snippet": {"type": "string"}, "page": {"type": "integer"}}}
            for f in fields
        },
    }


class ExtractionService:
    def __init__(self) -> None:
        self._anthropic = None
        if settings.anthropic_api_key:
            try:
                import anthropic

                self._anthropic = anthropic.Anthropic(api_key=settings.anthropic_api_key)
            except Exception as exc:
                logger.warning("Anthropic client init failed: %s", exc)

    async def extract_document(
        self,
        file_bytes: bytes,
        document_type: str,
        file_name: str = "document.pdf",
    ) -> list[dict[str, Any]]:
        """Extract structured fields from a document. Returns list of field dicts."""
        # Fast path for plain text / SWIFT LC files
        try:
            raw_decoded = file_bytes.decode("utf-8", errors="ignore")
            if "F20:" in raw_decoded or "Documentary Credit" in raw_decoded:
                parsed = self._parse_swift_lc_text(raw_decoded)
                if parsed:
                    return parsed
        except Exception:
            pass

        text_content, tesseract_confidence = self._run_tesseract(file_bytes)

        if tesseract_confidence >= settings.extraction_confidence_threshold and document_type != "lc":
            return self._parse_tesseract_output(text_content, document_type, tesseract_confidence)

        if self._anthropic:
            return await self._extract_with_claude(file_bytes, document_type, file_name)

        # Dev fallback: parse SWIFT-style text if present
        if b"F20:" in file_bytes or b"Documentary Credit" in file_bytes or "F20:" in text_content:
            return self._parse_swift_lc_text(text_content)

        return self._parse_tesseract_output(text_content, document_type, tesseract_confidence)

    def _run_tesseract(self, file_bytes: bytes) -> tuple[str, float]:
        try:
            import fitz  # PyMuPDF
            import pytesseract
            from PIL import Image
            import io

            doc = fitz.open(stream=file_bytes, filetype="pdf")
            texts = []
            confidences = []
            for page in doc:
                pix = page.get_pixmap(dpi=200)
                img = Image.open(io.BytesIO(pix.tobytes("png")))
                data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
                page_text = pytesseract.image_to_string(img)
                texts.append(page_text)
                confs = [int(c) for c in data["conf"] if str(c).lstrip("-").isdigit() and int(c) > 0]
                if confs:
                    confidences.append(sum(confs) / len(confs) / 100.0)

            full_text = "\n".join(texts)
            avg_conf = sum(confidences) / len(confidences) if confidences else 0.3
            return full_text, avg_conf
        except Exception as exc:
            logger.warning("Tesseract extraction failed: %s", exc)
            try:
                return file_bytes.decode("utf-8", errors="ignore"), 0.5
            except Exception:
                return "", 0.1

    async def _extract_with_claude(
        self, file_bytes: bytes, document_type: str, file_name: str
    ) -> list[dict[str, Any]]:
        import base64

        prompt = _load_prompt(document_type)
        schema = _load_schema(document_type)
        b64 = base64.standard_b64encode(file_bytes).decode("utf-8")

        message = self._anthropic.messages.create(
            model=settings.anthropic_model,
            max_tokens=4096,
            messages=[
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "document",
                            "source": {
                                "type": "base64",
                                "media_type": "application/pdf",
                                "data": b64,
                            },
                        },
                        {"type": "text", "text": prompt},
                    ],
                }
            ],
            tools=[
                {
                    "name": "extract_fields",
                    "description": f"Extract structured fields from {document_type}",
                    "input_schema": schema,
                }
            ],
            tool_choice={"type": "tool", "name": "extract_fields"},
        )

        for block in message.content:
            if block.type == "tool_use":
                return self._schema_to_fields(block.input, document_type)

        return []

    def _schema_to_fields(self, data: dict[str, Any], document_type: str) -> list[dict[str, Any]]:
        fields = []
        for field_name, field_data in data.items():
            if isinstance(field_data, dict):
                fields.append(
                    {
                        "field_name": field_name,
                        "field_value": str(field_data.get("value", "")),
                        "confidence_score": float(field_data.get("confidence", 0.8)),
                        "raw_text_snippet": field_data.get("snippet"),
                        "page_number": field_data.get("page"),
                    }
                )
            elif field_data is not None:
                fields.append(
                    {
                        "field_name": field_name,
                        "field_value": str(field_data),
                        "confidence_score": 0.7,
                        "raw_text_snippet": None,
                        "page_number": 1,
                    }
                )
        return fields

    def _parse_tesseract_output(
        self, text: str, document_type: str, confidence: float
    ) -> list[dict[str, Any]]:
        fields = []
        field_names = DOCUMENT_FIELD_MAP.get(document_type, [])
        for name in field_names:
            fields.append(
                {
                    "field_name": name,
                    "field_value": None,
                    "confidence_score": confidence * 0.5,
                    "raw_text_snippet": text[:500] if text else None,
                    "page_number": 1,
                }
            )
        return fields

    def _parse_swift_lc_text(self, text: str) -> list[dict[str, Any]]:
        """Parse SWIFT MT700-style LC text (like the provided example)."""
        import re

        def search_pattern(patterns: list[str]) -> tuple[str | None, str | None]:
            for pat in patterns:
                m = re.search(pat, text, re.IGNORECASE | re.DOTALL)
                if m:
                    val = m.group(1).strip()
                    return val, m.group(0)[:300]
            return None, None

        fields_extractors: dict[str, list[str]] = {
            "lc_reference_number": [
                r"F20:\s*Documentary Credit Number\s*\n\s*(\S+)",
                r"Transaction Reference:\s*(\S+)",
                r"F20:\s*(\S+)",
            ],
            "issue_date": [
                r"F31C:\s*Date of Issue\s*\n\s*(?:[\d]+)?\s*([^\n]+)",
                r"F31C:\s*([^\n]+)",
            ],
            "expiry_date": [
                r"F31D:.*?Date:\s*(?:[\d]+)?\s*([^\n]+)",
                r"F31D:\s*([^\n]+)",
            ],
            "latest_shipment_date": [
                r"F44C:\s*Latest Date of Shipment\s*\n\s*(?:[\d]+)?\s*([^\n]+)",
                r"F44C:\s*([^\n]+)",
            ],
            "applicant": [
                r"F50:\s*Applicant\s*\n(.*?)(?=\n\s*F\d{2}[A-Z]?:|\n\s*Page|\n\s*F32B:)",
            ],
            "beneficiary": [
                r"F59:\s*Beneficiary\s*\n(?:Name and Address:\s*\n)?(.*?)(?=\n\s*F\d{2}[A-Z]?:|\n\s*F32B:|\n\s*Page)",
            ],
            "currency": [
                r"Currency:\s*([A-Z]{3})",
                r"F32B:.*?Currency:\s*([A-Z]{3})",
                r"F32B:\s*([A-Z]{3})",
            ],
            "amount": [
                r"Amount:\s*([\d,]+(?:\.\d+)?)",
                r"F32B:.*?Amount:\s*([\d,]+(?:\.\d+)?)",
            ],
            "amount_tolerance": [
                r"F39A:.*?Tolerance 1:\s*(\d+)",
                r"Tolerance 1:\s*(\d+)",
            ],
            "port_of_loading": [
                r"F44E:.*?\n\s*(.*?)(?=\n\s*F44F:|\n\s*F44C:|\n\s*F45A:|\n\s*Page)",
            ],
            "port_of_discharge": [
                r"F44F:.*?\n\s*(.*?)(?=\n\s*F44C:|\n\s*F45A:|\n\s*F46A:|\n\s*Page)",
            ],
            "goods_description": [
                r"F45A:.*?\n\s*(.*?)(?=\n\s*F46A:|\n\s*Page)",
            ],
            "required_documents": [
                r"F46A:.*?\n\s*(.*?)(?=\n\s*F47A:|\n\s*F48:|\n\s*Page\s+\d+)",
            ],
            "partial_shipments": [
                r"F43P:\s*Partial Shipments\s*\n\s*([^\n]+)",
                r"F43P:\s*([^\n]+)",
            ],
            "transhipment": [
                r"F43T:\s*Transhipment\s*\n\s*([^\n]+)",
                r"F43T:\s*([^\n]+)",
            ],
        }

        fields = []
        for name, patterns in fields_extractors.items():
            val, snippet = search_pattern(patterns)
            if val:
                # Clean up extracted text
                cleaned = re.sub(r"\s+", " ", val.replace("\n", " ")).strip()
                # Remove artifacts like "#70100,00#" or "Page 2 of 5" if present inside text
                cleaned = re.sub(r"Page \d+ of \d+", "", cleaned).strip()
                fields.append(
                    {
                        "field_name": name,
                        "field_value": cleaned,
                        "confidence_score": 0.95,
                        "raw_text_snippet": snippet,
                        "page_number": 1,
                    }
                )

        return fields


extraction_service = ExtractionService()
