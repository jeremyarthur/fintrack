"""Entrypoint de FinTrack API."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select

from .config import get_settings
from .database import Base, SessionLocal, engine
from .models import Category, User
from .routers import auth, categories, imports, reports, transactions
from .security import hash_password

DEFAULT_CATEGORIES = [
    "Comida",
    "Transporte",
    "Vivienda",
    "Salud",
    "Ocio",
    "Trabajo",
    "Educacion",
    "Otros",
]


def _seed_db() -> None:
    settings = get_settings()
    with SessionLocal() as db:
        if db.scalar(select(Category).limit(1)) is None:
            db.add_all(Category(name=name) for name in DEFAULT_CATEGORIES)
        user = db.scalar(select(User).where(User.username == settings.admin_user))
        if user is None:
            user = User(username=settings.admin_user, password_hash=hash_password(settings.admin_password))
            db.add(user)
        else:
            user.password_hash = hash_password(settings.admin_password)
        db.commit()


def _ensure_schema() -> None:
    if engine.url.get_backend_name() == "postgresql":
        from sqlalchemy import text

        with engine.connect() as conn:
            conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{get_settings().db_schema}"'))
            conn.commit()


@asynccontextmanager
async def lifespan(_: FastAPI):
    _ensure_schema()
    Base.metadata.create_all(bind=engine)
    _seed_db()
    yield


app = FastAPI(title="FinTrack API", version="1.0.0", lifespan=lifespan)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/api")
app.include_router(categories.router, prefix="/api")
app.include_router(transactions.router, prefix="/api")
app.include_router(reports.router, prefix="/api")
app.include_router(imports.router, prefix="/api")


@app.get("/health")
def health():
    return {"status": "ok", "service": "fintrack"}