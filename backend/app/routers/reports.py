"""Reportes: resumen mensual, exportacion CSV y PDF."""

import csv
import io
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import Response, StreamingResponse
from reportlab.lib import colors
from reportlab.lib.pagesizes import LETTER
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..database import get_db
from ..deps import get_current_user
from ..models import Transaction, User
from ..plans import can_export, history_cutoff
from ..schemas import CategoryTotal, SummaryOut

router = APIRouter(tags=["reports"])


def _window(year: int | None, month: int | None) -> tuple[str | None, str | None]:
    if year is None:
        return None, None
    start = f"{year}-01-01"
    end = f"{year + 1}-01-01"
    if month is not None:
        start = f"{year}-{month:02d}-01"
        end = f"{year + 1}-01-01" if month == 12 else f"{year}-{month + 1:02d}-01"
    return start, end


def _filters(year: int | None, month: int | None, db: Session, user: User):
    statement = select(Transaction).options(selectinload(Transaction.category))
    statement = statement.where(Transaction.user_id == user.id)
    start, end = _window(year, month)
    if start:
        statement = statement.where(Transaction.date >= start, Transaction.date < end)
    cutoff = history_cutoff(user)
    if cutoff is not None:
        statement = statement.where(Transaction.date >= cutoff.isoformat())
    return db.scalars(statement).all()


@router.get("/summary", response_model=SummaryOut)
def summary(
    year: int = Query(default=None),
    month: int = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    rows = _filters(year, month, db, user)
    income = 0.0
    expense = 0.0
    by_kind_category: dict[tuple[str, str], list[float]] = defaultdict(list)
    for tx in rows:
        name = tx.category.name if tx.category else "Sin categoria"
        amount = float(tx.amount)
        by_kind_category[(tx.kind, name)].append(amount)
        if tx.kind == "income":
            income += amount
        else:
            expense += amount
    totals = sorted(
        (
            CategoryTotal(
                category=name,
                kind=kind,
                total=round(sum(values), 2),
                count=len(values),
            )
            for (kind, name), values in by_kind_category.items()
        ),
        key=lambda t: t.total,
        reverse=True,
    )
    return SummaryOut(
        year=year or 0,
        month=month or 0,
        income=round(income, 2),
        expense=round(expense, 2),
        balance=round(income - expense, 2),
        by_category=totals,
    )


@router.get("/export/csv")
def export_csv(
    year: int | None = Query(default=None),
    month: int | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not can_export(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="La exportacion es una funcionalidad Premium")
    rows = _filters(year, month, db, user)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["fecha", "tipo", "categoria", "descripcion", "monto"])
    for tx in rows:
        writer.writerow(
            [
                tx.date.isoformat(),
                tx.kind,
                tx.category.name if tx.category else "",
                tx.description,
                f"{tx.amount:.2f}",
            ]
        )
    filename = f"fintrack-{year or 'todo'}-{month or 'todo'}.csv"
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/export/pdf")
def export_pdf(
    year: int | None = Query(default=None),
    month: int | None = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    if not can_export(user):
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="La exportacion es una funcionalidad Premium")
    rows = _filters(year, month, db, user)
    income = sum(tx.amount for tx in rows if tx.kind == "income")
    expense = sum(tx.amount for tx in rows if tx.kind == "expense")

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=LETTER, rightMargin=0.8 * inch, leftMargin=0.8 * inch)
    styles = getSampleStyleSheet()

    period = "Todos los meses" if month is None else f"{month:02d}-{year}"
    header = [Paragraph(f"FinTrack - Informe mensual", styles["Title"])]
    header.append(Paragraph(f"Periodo: <b>{period}</b>", styles["Normal"]))
    header.append(Paragraph(f"Ingresos: <b>{income:,.2f}</b>", styles["Normal"]))
    header.append(Paragraph(f"Gastos: <b>{expense:,.2f}</b>", styles["Normal"]))
    header.append(Paragraph(f"Balance: <b>{income - expense:,.2f}</b>", styles["Normal"]))
    header.append(Spacer(1, 12))

    data = [["Fecha", "Tipo", "Categoria", "Descripcion", "Monto"]]
    for tx in rows:
        data.append(
            [
                tx.date.isoformat(),
                tx.kind,
                tx.category.name if tx.category else "",
                tx.description,
                f"{tx.amount:,.2f}",
            ]
        )
    table = Table(data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f1f5f9")]),
                ("ALIGN", (4, 0), (4, -1), "RIGHT"),
            ]
        )
    )
    doc.build(header + [table])
    filename = f"fintrack-{year or 'todo'}-{month or 'todo'}.pdf"
    return Response(
        content=buffer.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )