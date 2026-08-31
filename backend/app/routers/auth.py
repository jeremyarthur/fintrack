"""Autenticacion: registro de nuevos usuarios y login JWT."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..defaults import DEFAULT_CATEGORIES
from ..models import Category, User
from ..schemas import RegisterIn, TokenIn, TokenOut
from ..security import create_token, hash_password, verify_password

router = APIRouter(tags=["auth"])


@router.post("/auth/login", response_model=TokenOut)
def login(payload: TokenIn, db: Session = Depends(get_db)):
    settings = get_settings()
    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Credenciales invalidas")
    token = create_token(user.username, settings.secret_key, settings.token_expire_minutes)
    return TokenOut(access_token=token)


@router.post("/auth/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    settings = get_settings()
    username = payload.username.strip()
    if db.scalar(select(User).where(User.username == username)):
        raise HTTPException(status.HTTP_409_CONFLICT, detail="El usuario ya existe")
    user = User(username=username, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()
    db.add_all(Category(name=name, user_id=user.id) for name in DEFAULT_CATEGORIES)
    db.commit()
    token = create_token(user.username, settings.secret_key, settings.token_expire_minutes)
    return TokenOut(access_token=token)