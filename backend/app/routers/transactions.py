"""Transacciones: listado con filtros y CRUD (por usuario)."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user
from ..models import Category, Transaction, User
from ..schemas import TransactionIn, TransactionOut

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
    if not _category_owned(db, user, payload.category_id):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Categoria invalida")
    transaction = Transaction(**payload.model_dump(), user_id=user.id)
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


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