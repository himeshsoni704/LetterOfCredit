from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict


class ChecklistCacheCreate(BaseModel):
    doc_type: str
    checklist: list[str]
    source: str
    status: str = "pending_review"


class ChecklistCacheUpdate(BaseModel):
    checklist: list[str] | None = None
    status: str | None = None
    version: int | None = None


class ChecklistCacheResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    doc_type: str
    checklist: list[str]
    version: int
    source: str
    status: str
    created_at: datetime
    updated_at: datetime
