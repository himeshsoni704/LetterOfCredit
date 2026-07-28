import json
import uuid
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.models import AuditLog


async def log_audit(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    transaction_id: uuid.UUID | None = None,
    before_value: dict | str | None = None,
    after_value: dict | str | None = None,
) -> None:
    def serialize(value: dict | str | None) -> str | None:
        if value is None:
            return None
        if isinstance(value, dict):
            return json.dumps(value)
        return value

    entry = AuditLog(
        transaction_id=transaction_id,
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        before_value=serialize(before_value),
        after_value=serialize(after_value),
        timestamp=datetime.utcnow(),
    )
    db.add(entry)
