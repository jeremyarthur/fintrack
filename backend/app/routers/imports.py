"""Importacion de transacciones desde CSV."""

import io
from collections import Counter

import pandas as pd
from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import Category, Transaction, User
from ..plans import can_create_transaction
from ..schemas import ImportResult

router = APIRouter(tags=["imports"])

# columnas aceptadas junto a su nombre canonico
_ALIASES = {
    "fecha": "fecha",
    "descripcion": "descripcion",
    "monto": "monto",
    "categoria": "categoria",
    "tipo": "tipo",
}
KNOWN_CATEGORIES = ["comida", "transporte", "vivienda", "salud", "ocio", "trabajo", "educacion", "otros"]


def _parse_categories(raw: pd.Series | None):
    return {c for c in (x.strip().title() for x in raw.dropna().astype(str).tolist()) if c} if raw is not None else set()


@router.post("/import/csv", response_model=ImportResult, status_code=status.HTTP_201_CREATED)
def import_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    content = file.file.read()
    try:
        frame = pd.read_csv(io.BytesIO(content), sep=None, engine="python", skipinitialspace=True)
    except Exception as exc:
        return ImportResult(created=0, errors=[f"Archivo invalido: {exc}"])

    # normaliza nombres de columnas a canonico (tolera espacios, mayusculas, BOM)
    frame.columns = [
        str(c).strip().lstrip("\ufeff").lower().replace(" ", "_")
        for c in frame.columns
    ]
    missing = [c for c in ("fecha", "descripcion", "monto") if c not in frame.columns]
    if missing:
        return ImportResult(created=0, errors=[f"Faltan columnas: {', '.join(missing)}"])

    def try_date(value):
        text = str(value).strip()
        if not text:
            return None
        try:
            return pd.to_datetime(text, format="%Y-%m-%d")
        except (ValueError, TypeError):
            pass
        for dayfirst in (True, False):
            parsed = pd.to_datetime(text, errors="coerce", dayfirst=dayfirst)
            if parsed is not None and not pd.isna(parsed):
                return parsed
        return None

    created = 0
    errors: list[str] = []
    month_counter: Counter = Counter()
    for idx, row in frame.iterrows():
        fecha = try_date(row.get("fecha"))
        if fecha is None:
            errors.append(f"fila {idx + 2}: fecha invalida")
            continue
        try:
            monto = float(str(row["monto"]).replace(",", ".").replace("$", "").strip())
        except (ValueError, TypeError):
            errors.append(f"fila {idx + 2}: monto invalido")
            continue
        if monto == 0:
            errors.append(f"fila {idx + 2}: monto cero, se omite")
            continue
        tipo_raw = str(row.get("tipo", "")).strip().lower()
        if tipo_raw in ("ingreso", "income"):
            kind = "income"
        elif tipo_raw in ("gasto", "expense", "gasto"):
            kind = "expense"
        else:
            kind = "income" if monto > 0 else "expense"
        amount = abs(monto)

        # Los usuarios gratuitos tienen limite mensual (consistente con el dashboard)
        if not can_create_transaction(db, user):
            errors.append(f"fila {idx + 2}: has alcanzado el limite mensual del plan gratuito")
            continue

        categoria_raw = str(row.get("categoria", "")).strip() if pd.notna(row.get("categoria")) and row.get("categoria") != "" else ""
        if categoria_raw:
            name = categoria_raw.strip().title()
        else:
            name = "otros"
        categoria = db.scalar(
            select(Category).where(Category.user_id == user.id, Category.name == name)
        )
        if categoria is None:
            categoria = Category(name=name, user_id=user.id)
            db.add(categoria)
            db.flush()

        db.add(
            Transaction(
                date=fecha.date(),
                kind=kind,
                amount=amount,
                description=str(row["descripcion"]).strip(),
                category_id=categoria.id,
                user_id=user.id,
            )
        )
        created += 1
        month_counter[(fecha.year, fecha.month)] += 1

    db.commit()
    year = month = None
    if month_counter:
        year, month = month_counter.most_common(1)[0][0]
    return ImportResult(created=created, errors=errors[:20], year=year, month=month)