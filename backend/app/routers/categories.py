"""Categorias de transacciones (por usuario)."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Category, User
from ..plans import can_create_category
from ..schemas import CategoryCreate, CategoryOut

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get("", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return list(
        db.scalars(select(Category).where(Category.user_id == user.id).order_by(Category.name))
    )


@router.post("", response_model=CategoryOut, status_code=status.HTTP_201_CREATED)
def create_category(
    payload: CategoryCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    name = payload.name.strip()
    existing = db.scalar(
        select(Category).where(Category.user_id == user.id, Category.name == name)
    )
    if existing:
        raise HTTPException(status.HTTP_409_CONFLICT, detail="Categoria ya existe")
    if not can_create_category(db, user):
        raise HTTPException(
            status.HTTP_402_PAYMENT_REQUIRED,
            detail="Has alcanzado el limite de categorias del plan gratuito. Actualiza a Premium para crear mas.",
        )
    category = Category(name=name, user_id=user.id)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(
    category_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    category = db.scalar(
        select(Category).where(Category.id == category_id, Category.user_id == user.id)
    )
    if not category:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Categoria no encontrada")
    for transaction in category.transactions:
        transaction.category_id = None
    db.delete(category)
    db.commit()