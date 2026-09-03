"""Autenticacion: registro de nuevos usuarios y login JWT."""

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..defaults import DEFAULT_CATEGORIES
from ..deps import get_current_user
from ..logging_config import get_logger
from ..ratelimit import limiter
from ..models import Category, User
from ..schemas import RegisterIn, TokenIn, TokenOut, UserOut
from ..security import create_token, hash_password, verify_password

router = APIRouter(tags=["auth"])
logger = get_logger("fintrack.auth")


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)):
    return user


@router.post("/auth/login", response_model=TokenOut)
@limiter.limit(lambda: get_settings().login_rate_limit)
def login(request: Request, payload: TokenIn, db: Session = Depends(get_db)):
    settings = get_settings()
    user = db.scalar(select(User).where(User.username == payload.username.strip()))
    if not user or not verify_password(payload.password, user.password_hash):
        logger.warning("login_failed", extra={"username": payload.username.strip(), "ip": _client_ip(request)})
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Credenciales invalidas")
    logger.info("login_success", extra={"username": user.username, "ip": _client_ip(request)})
    token = create_token(user.username, settings.secret_key, settings.token_expire_minutes)
    return TokenOut(access_token=token)


@router.post("/auth/register", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
@limiter.limit(lambda: get_settings().register_rate_limit)
def register(request: Request, payload: RegisterIn, db: Session = Depends(get_db)):
    settings = get_settings()
    username = payload.username.strip()
    if db.scalar(select(User).where(User.username == username)):
        logger.warning("register_conflict", extra={"username": username, "ip": _client_ip(request)})
        raise HTTPException(status.HTTP_409_CONFLICT, detail="El usuario ya existe")
    user = User(username=username, password_hash=hash_password(payload.password))
    db.add(user)
    db.flush()
    db.add_all(Category(name=name, user_id=user.id) for name in DEFAULT_CATEGORIES)
    db.commit()
    logger.info("register_success", extra={"username": username, "ip": _client_ip(request)})
    token = create_token(user.username, settings.secret_key, settings.token_expire_minutes)
    return TokenOut(access_token=token)