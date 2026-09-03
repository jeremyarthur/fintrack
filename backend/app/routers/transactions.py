"""Transacciones: listado con filtros y CRUD (por usuario)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user
from ..models import Category, Transaction, User
from ..plans import can_create_transaction, date_before_cutoff, history_cutoff, is_premium
from ..schemas import BulkIds, BulkResult, BulkUpdateIn, TransactionIn, TransactionOut

router = APIRouter(prefix="/transactions", tags=["transactions"])


def _order_by_date_desc():
    return Transaction.date.desc(), Transaction.id.desc()


def _category_owned(db: Session, user: User, category_id: int | None) -> bool:
    if category_id is None:
        return True
    return (
        db.scalar(
            select(Category).where(
                Category.id == category_id, Category.user_id == user.id
            )
        )
        is not None
    )


@router.get("", response_model=list[TransactionOut])
def list_transactions(
    year: int | None = Query(default=None),
    month: int | None = Query(default=None),
    kind: str | None = Query(default=None),
    category_id: int | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    statement = select(Transaction).options(selectinload(Transaction.category))
    statement = statement.where(Transaction.user_id == user.id)
    if kind in ("income", "expense"):
        statement = statement.where(Transaction.kind == kind)
    if category_id is not None:
        statement = statement.where(Transaction.category_id == category_id)
    if year is not None:
        statement = statement.where(Transaction.date >= f"{year}-01-01")
        if month is not None:
            statement = statement.where(Transaction.date >= f"{year}-{month:02d}-01").where(
                Transaction.date < _next_month(year, month)
            )
    # los usuarios free solo ven el historial reciente
    cutoff = history_cutoff(user)
    if cutoff is not None:
        statement = statement.where(Transaction.date >= cutoff.isoformat())
    statement = statement.order_by(*_order_by_date_desc())
    return list(db.scalars(statement))


def _next_month(year: int, month: int) -> str:
    if month == 12:
        return f"{year + 1}-01-01"
    return f"{year}-{month + 1:02d}-01"


@router.post("", response_model=TransactionOut, status_code=status.HTTP_201_CREATED)
def create_transaction(
    payload: TransactionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not is_premium(user) and date_before_cutoff(user, payload.date):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="El plan gratuito solo permite gestionar meses recientes")
    if not _category_owned(db, user, payload.category_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Categoria invalida")
    if not can_create_transaction(db, user):
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            detail="Has alcanzado el limite mensual del plan gratuito. Actualiza a Premium para transacciones ilimitadas.",
        )
    transaction = Transaction(**payload.model_dump(), user_id=user.id)
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


@router.post("/bulk-delete", response_model=BulkResult)
def bulk_delete_transactions(
    payload: BulkIds,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    ids = set(payload.ids)
    statement = select(Transaction).where(
        Transaction.user_id == user.id, Transaction.id.in_(ids)
    )
    rows = list(db.scalars(statement))
    if not is_premium(user):
        rows = [
            tx for tx in rows
            if not date_before_cutoff(user, tx.date)
        ]
    deleted = 0
    for tx in rows:
        db.delete(tx)
        deleted += 1
    db.commit()
    return BulkResult(updated=deleted)


@router.patch("/bulk", response_model=BulkResult)
def bulk_update_transactions(
    payload: BulkUpdateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if payload.category_id is not None and not _category_owned(db, user, payload.category_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Categoria invalida")
    if payload.category_id is None and payload.kind is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Nada que actualizar")

    ids = set(payload.ids)
    statement = select(Transaction).where(
        Transaction.user_id == user.id, Transaction.id.in_(ids)
    )
    rows = list(db.scalars(statement))
    skipped = 0
    for tx in rows:
        if not is_premium(user) and date_before_cutoff(user, tx.date):
            skipped += 1
            continue
        if payload.category_id is not None:
            tx.category_id = payload.category_id
        if payload.kind is not None:
            tx.kind = payload.kind
    db.commit()
    return BulkResult(updated=len(rows) - skipped, skipped=skipped)


@router.get("/{transaction_id}", response_model=TransactionOut)
def get_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == user.id
        )
    )
    if not transaction:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Transaccion no encontrada")
    return transaction


@router.patch("/{transaction_id}", response_model=TransactionOut)
def update_transaction(
    transaction_id: int,
    payload: TransactionIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == user.id
        )
    )
    if not transaction:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Transaccion no encontrada")
    if not is_premium(user) and date_before_cutoff(user, payload.date):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="El plan gratuito solo permite gestionar meses recientes")
    if not _category_owned(db, user, payload.category_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Categoria invalida")
    for field, value in payload.model_dump().items():
        setattr(transaction, field, value)
    db.commit()
    db.refresh(transaction)
    return transaction


@router.delete("/{transaction_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    transaction = db.scalar(
        select(Transaction).where(
            Transaction.id == transaction_id, Transaction.user_id == user.id
        )
    )
    if not transaction:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Transaccion no encontrada")
    db.delete(transaction)
    db.commit()