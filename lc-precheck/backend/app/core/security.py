from dataclasses import dataclass
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import get_db
from app.models import User

security = HTTPBearer(auto_error=False)
settings = get_settings()


@dataclass
class CurrentUser:
    id: UUID
    company_id: UUID
    email: str
    name: str
    role: str


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: AsyncSession = Depends(get_db),
) -> CurrentUser:
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")

    token = credentials.credentials

    # Dev mode bypass for local development without Supabase
    if token == "dev-token" and settings.debug:
        from app.models import Company, User

        result = await db.execute(select(User).where(User.auth_provider_id == "dev-user"))
        user = result.scalar_one_or_none()
        if user is None:
            company = Company(name="Dev Company", type="exporter", country="AE")
            db.add(company)
            await db.flush()
            user = User(
                company_id=company.id,
                email="dev@lcprecheck.local",
                name="Dev User",
                auth_provider_id="dev-user",
                role="admin",
            )
            db.add(user)
            await db.flush()

        return CurrentUser(
            id=user.id,
            company_id=user.company_id,
            email=user.email,
            name=user.name,
            role=user.role,
        )

    try:
        payload = jwt.decode(
            token,
            settings.supabase_jwt_secret or "dev-secret-change-me",
            algorithms=["HS256"],
            options={"verify_aud": False},
        )
        auth_provider_id: str | None = payload.get("sub")
        if not auth_provider_id:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    except JWTError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token") from exc

    result = await db.execute(select(User).where(User.auth_provider_id == auth_provider_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")

    return CurrentUser(
        id=user.id,
        company_id=user.company_id,
        email=user.email,
        name=user.name,
        role=user.role,
    )
