from datetime import date, datetime
from enum import Enum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class CompanyType(str, Enum):
    exporter = "exporter"
    importer = "importer"
    freight_forwarder = "freight_forwarder"
    bank = "bank"


class TransactionStatus(str, Enum):
    draft = "draft"
    processing = "processing"
    reviewed = "reviewed"
    completed = "completed"


class DocumentType(str, Enum):
    lc = "lc"
    commercial_invoice = "commercial_invoice"
    packing_list = "packing_list"
    bill_of_lading = "bill_of_lading"
    insurance_certificate = "insurance_certificate"
    certificate_of_origin = "certificate_of_origin"
    inspection_certificate = "inspection_certificate"


class OCRStatus(str, Enum):
    pending = "pending"
    processing = "processing"
    done = "done"
    failed = "failed"


class ValidationStatus(str, Enum):
    pass_ = "pass"
    fail = "fail"
    warning = "warning"


class Severity(str, Enum):
    major = "major"
    minor = "minor"


# --- Auth / Company ---


class CompanyCreate(BaseModel):
    name: str
    type: CompanyType = CompanyType.exporter
    country: str | None = None


class CompanyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    type: str
    country: str | None
    created_at: datetime


class UserRegister(BaseModel):
    email: EmailStr
    name: str
    auth_provider_id: str
    company: CompanyCreate


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    email: str
    name: str
    role: str
    created_at: datetime


# --- Transactions ---


class TransactionCreate(BaseModel):
    lc_reference_number: str | None = None


class TransactionUpdate(BaseModel):
    lc_reference_number: str | None = None
    status: TransactionStatus | None = None
    beneficiary: str | None = None
    applicant: str | None = None
    currency: str | None = None
    amount: float | None = None
    issue_date: date | None = None
    expiry_date: date | None = None
    latest_shipment_date: date | None = None
    port_of_loading: str | None = None
    port_of_discharge: str | None = None


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    created_by: UUID
    lc_reference_number: str | None
    status: str
    beneficiary: str | None
    applicant: str | None
    currency: str | None
    amount: float | None
    issue_date: date | None
    expiry_date: date | None
    latest_shipment_date: date | None
    port_of_loading: str | None
    port_of_discharge: str | None
    required_documents: str | None
    created_at: datetime
    updated_at: datetime


class TransactionListResponse(BaseModel):
    items: list[TransactionResponse]
    total: int


# --- Documents ---


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    transaction_id: UUID
    document_type: str
    file_url: str
    file_name: str
    uploaded_by: UUID
    uploaded_at: datetime
    ocr_status: str
    verification_status: str = "verified"
    classification_confidence: float | None = None
    classification_source: str = "manual"


# --- Extracted Fields ---


class ExtractedFieldResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_id: UUID
    field_name: str
    field_value: str | None
    confidence_score: float | None
    raw_text_snippet: str | None
    page_number: int | None
    verified_by_user: bool
    corrected_value: str | None


class FieldCorrection(BaseModel):
    field_id: UUID
    corrected_value: str
    verified: bool = True


class FieldCorrectionBatch(BaseModel):
    corrections: list[FieldCorrection]


# --- Validation ---


class ValidationResultResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    transaction_id: UUID
    rule_id: UUID
    status: str
    expected_value: str | None
    actual_value: str | None
    severity: str
    explanation: str
    created_at: datetime
    rule_code: str | None = None
    rule_description: str | None = None


class ComplianceReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    transaction_id: UUID
    compliance_score: float
    total_checks: int
    passed: int
    major_discrepancies: int
    minor_discrepancies: int
    missing_documents: str | None
    generated_at: datetime
    pdf_url: str | None
    validation_results: list[ValidationResultResponse] = Field(default_factory=list)
    excluded_documents: list[dict] = Field(default_factory=list)


class ExtractionStatusResponse(BaseModel):
    document_id: UUID
    ocr_status: str
    fields: list[ExtractedFieldResponse] = Field(default_factory=list)


class MessageResponse(BaseModel):
    message: str
