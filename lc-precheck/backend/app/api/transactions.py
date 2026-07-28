import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.database import get_db
from app.core.security import CurrentUser, get_current_user
from app.models import Company, LCTransaction, User
from app.schemas import (
    CompanyResponse,
    TransactionCreate,
    TransactionListResponse,
    TransactionResponse,
    TransactionUpdate,
    UserRegister,
    UserResponse,
)
from app.services.audit_service import log_audit

router = APIRouter(prefix="/auth", tags=["auth"])
transactions_router = APIRouter(prefix="/transactions", tags=["transactions"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register_user(payload: UserRegister, db: AsyncSession = Depends(get_db)) -> User:
    existing = await db.execute(select(User).where(User.email == payload.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    company = Company(
        name=payload.company.name,
        type=payload.company.type.value,
        country=payload.company.country,
    )
    db.add(company)
    await db.flush()

    user = User(
        company_id=company.id,
        email=payload.email,
        name=payload.name,
        auth_provider_id=payload.auth_provider_id,
        role="admin",
    )
    db.add(user)
    await db.flush()

    await log_audit(
        db,
        user_id=user.id,
        action="register",
        entity_type="user",
        entity_id=str(user.id),
        after_value={"email": user.email, "company_id": str(company.id)},
    )
    return user


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> User:
    result = await db.execute(select(User).where(User.id == current_user.id))
    user = result.scalar_one()
    return user


@router.get("/company", response_model=CompanyResponse)
async def get_company(current_user: CurrentUser = Depends(get_current_user), db: AsyncSession = Depends(get_db)) -> Company:
    result = await db.execute(select(Company).where(Company.id == current_user.company_id))
    return result.scalar_one()


@transactions_router.post("", response_model=TransactionResponse, status_code=status.HTTP_201_CREATED)
async def create_transaction(
    payload: TransactionCreate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LCTransaction:
    tx = LCTransaction(
        company_id=current_user.company_id,
        created_by=current_user.id,
        lc_reference_number=payload.lc_reference_number,
        status="draft",
    )
    db.add(tx)
    await db.flush()
    await log_audit(
        db,
        user_id=current_user.id,
        action="create",
        entity_type="transaction",
        entity_id=str(tx.id),
        transaction_id=tx.id,
    )
    return tx


@transactions_router.get("", response_model=TransactionListResponse)
async def list_transactions(
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    skip: int = 0,
    limit: int = 50,
) -> TransactionListResponse:
    count_q = await db.execute(
        select(func.count()).select_from(LCTransaction).where(LCTransaction.company_id == current_user.company_id)
    )
    total = count_q.scalar() or 0

    result = await db.execute(
        select(LCTransaction)
        .where(LCTransaction.company_id == current_user.company_id)
        .order_by(LCTransaction.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    items = list(result.scalars().all())
    return TransactionListResponse(items=items, total=total)


@transactions_router.get("/{transaction_id}", response_model=TransactionResponse)
async def get_transaction(
    transaction_id: uuid.UUID,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LCTransaction:
    tx = await _get_transaction_or_404(db, transaction_id, current_user.company_id)
    return tx


@transactions_router.patch("/{transaction_id}", response_model=TransactionResponse)
async def update_transaction(
    transaction_id: uuid.UUID,
    payload: TransactionUpdate,
    current_user: CurrentUser = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> LCTransaction:
    tx = await _get_transaction_or_404(db, transaction_id, current_user.company_id)
    update_data = payload.model_dump(exclude_unset=True)
    if "status" in update_data and update_data["status"]:
        update_data["status"] = update_data["status"].value
    for key, value in update_data.items():
        setattr(tx, key, value)
    await log_audit(
        db,
        user_id=current_user.id,
        action="update",
        entity_type="transaction",
        entity_id=str(tx.id),
        transaction_id=tx.id,
        after_value=update_data,
    )
    return tx


async def _get_transaction_or_404(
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
