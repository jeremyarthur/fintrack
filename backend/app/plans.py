"""Limites del plan free vs premium y helpers de verificacion."""

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Category, Transaction, User

FREE_MONTHLY_TRANSACTIONS = 50
FREE_MAX_CATEGORIES = 5
FREE_HISTORY_MONTHS = 3
FREE_EXPORT = False  # free no puede exportar PDF ni CSV completo


def is_premium(user: User) -> bool:
    return user.has_premium


def current_month_transaction_count(db: Session, user_id: int) -> int:
    today = date.today()
    start = f"{today.year}-{today.month:02d}-01"
    end = _next_month(today.year, today.month)
    return db.scalar(
        select(func.count(Transaction.id)).where(
            Transaction.user_id == user_id,
            Transaction.date >= start,
            Transaction.date < end,
        )
    ) or 0


def _next_month(year: int, month: int) -> str:
    if month == 12:
        return f"{year + 1}-01-01"
    return f"{year}-{month + 1:02d}-01"


def can_create_transaction(db: Session, user: User) -> bool:
    if is_premium(user):
        return True
    return current_month_transaction_count(db, user.id) < FREE_MONTHLY_TRANSACTIONS


def can_create_category(db: Session, user: User) -> bool:
    if is_premium(user):
        return True
    count = db.scalar(select(func.count(Category.id)).where(Category.user_id == user.id)) or 0
    return count < FREE_MAX_CATEGORIES


def can_export(user: User) -> bool:
    return is_premium(user) or FREE_EXPORT


def history_cutoff(user: User) -> date | None:
    if is_premium(user):
        return None  # historico completo
    # free: solo los ultimos N meses completos + el actual
    today = date.today()
    year, month = today.year, today.month
    for _ in range(FREE_HISTORY_MONTHS):
        year, month = (year - 1, 12) if month == 1 else (year, month - 1)
    return date(year, month, 1)


def date_before_cutoff(user: User, tx_date: date) -> bool:
    cutoff = history_cutoff(user)
    return cutoff is not None and tx_date < cutoff
