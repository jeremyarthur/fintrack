"""Migraciones ligeras para bases existentes.

Anade la columna user_id a categories/transactions (para aislar datos por
usuario) y elimina la restriccion UNIQUE global sobre categories.name, que
impediria que dos usuarios distintos tengan la misma categoria.
"""

from sqlalchemy import inspect, text

from .config import get_settings
from .database import engine

_DB_SCHEMA: str | None = None
_settings = get_settings()
if _settings.database_url.startswith(("postgres://", "postgresql://", "postgresql+psycopg://")):
    _DB_SCHEMA = _settings.db_schema


def _q(table: str) -> str:
    return f'"{_DB_SCHEMA}"."{table}"' if _DB_SCHEMA else f'"{table}"'


def run_migrations() -> None:
    inspector = inspect(engine)
    present = set(
        inspector.get_table_names(schema=_DB_SCHEMA) if _DB_SCHEMA else inspector.get_table_names()
    )

    with engine.begin() as conn:
        for table in ("categories", "transactions"):
            if table not in present:
                continue
            columns = {c["name"] for c in inspector.get_columns(table, schema=_DB_SCHEMA)}
            if "user_id" not in columns:
                conn.execute(text(f"ALTER TABLE {_q(table)} ADD COLUMN user_id INTEGER"))

        if "users" in present:
            users_cols = {c["name"] for c in inspector.get_columns("users", schema=_DB_SCHEMA)}
            for col in (
                "is_premium",
                "premium_until",
                "subscription_status",
                "stripe_customer_id",
                "stripe_subscription_id",
            ):
                if col not in users_cols:
                    col_type = "BOOLEAN DEFAULT FALSE" if col in ("is_premium",) else (
                        "VARCHAR(128)" if col in ("stripe_customer_id", "stripe_subscription_id")
                        else ("VARCHAR(32) DEFAULT 'inactive'" if col == "subscription_status" else "TIMESTAMP")
                    )
                    conn.execute(text(f"ALTER TABLE {_q('users')} ADD COLUMN {col} {col_type}"))

            first_user = conn.execute(text("SELECT id FROM users LIMIT 1")).scalar()
            if first_user is not None:
                for table in ("categories", "transactions"):
                    conn.execute(
                        text(f"UPDATE {_q(table)} SET user_id = :uid WHERE user_id IS NULL"),
                        {"uid": first_user},
                    )

        # elimina el UNIQUE global sobre name (admite dos "Comida" en usuarios distintos)
        for stmt in (
            "DROP INDEX IF EXISTS ix_categories_name",
            f'DROP INDEX IF EXISTS {_q("ix_categories_name")}',
        ):
            try:
                conn.execute(text(stmt))
            except Exception:
                pass

        for table in ("categories", "transactions"):
            conn.execute(
                text(f"CREATE INDEX IF NOT EXISTS ix_{table}_user_id ON {_q(table)} (user_id)")
            )