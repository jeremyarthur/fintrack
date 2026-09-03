"""Entrypoint de FinTrack API."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from sqlalchemy import select

from .config import get_settings
from .database import Base, SessionLocal, engine
from .defaults import DEFAULT_CATEGORIES
from .logging_config import get_logger, setup_logging
from .middleware import SecurityHeadersMiddleware
from .migrations import run_migrations
from .models import Category, User
from .ratelimit import limiter, rate_limit_exceeded_handler
from .routers import auth, billing, categories, imports, reports, transactions
from .security import hash_password

logger = get_logger("fintrack.main")


def _seed_db() -> None:
    settings = get_settings()
    if settings.is_production and not settings.admin_password:
        logger.warning(
            "admin_password_missing: en produccion debes definir ADMIN_PASSWORD. "
            "El usuario admin quedara deshabilitado hasta configurarlo."
        )
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == settings.admin_user))
        if user is None:
            user = User(
                username=settings.admin_user,
                password_hash=hash_password(settings.admin_password) if settings.admin_password else "",
            )
            user.is_active = bool(settings.admin_password)
            db.add(user)
            db.flush()
        elif settings.admin_password:
            user.password_hash = hash_password(settings.admin_password)
            user.is_active = True
            db.flush()
        existing = {
            c.name for c in db.scalars(select(Category).where(Category.user_id == user.id))
        }
        for name in DEFAULT_CATEGORIES:
            if name not in existing:
                db.add(Category(name=name, user_id=user.id))
        db.commit()


def _ensure_schema() -> None:
    if engine.url.get_backend_name() == "postgresql":
        from sqlalchemy import text

        with engine.connect() as conn:
            conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{get_settings().db_schema}"'))
            conn.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    setup_logging()
    settings = get_settings()
    limiter.enabled = settings.is_production
    if settings.is_production:
        if settings.secret_key == "dev-secret-change-me" or len(settings.secret_key) < 32:
            logger.warning(
                "SECRET_KEY insegura: usa una clave aleatoria de al menos 32 caracteres en produccion."
            )
        if not settings.admin_password:
            logger.warning("ADMIN_PASSWORD no definido: el usuario admin quedara deshabilitado.")
    _ensure_schema()
    run_migrations()
    Base.metadata.create_all(bind=engine)
    _seed_db()
    yield


app = FastAPI(title="FinTrack API", version="1.0.0", lifespan=lifespan)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded_handler)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(SlowAPIMiddleware)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(billing.router, prefix="/api")
app.include_router(categories.router, prefix="/api")
app.include_router(transactions.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(imports.router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok", "service": "fintrack"}