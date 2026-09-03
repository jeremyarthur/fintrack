"""Pruebas de la API de FinTrack."""

import io
import os

os.environ["DATABASE_URL"] = "sqlite:///./test_fintrack.db"
os.environ["SECRET_KEY"] = "test-secret"
os.environ["ADMIN_USER"] = "admin"
os.environ["ADMIN_PASSWORD"] = "testpass"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

import pytest
from fastapi.testclient import TestClient

from app.database import Base, engine


@pytest.fixture
def _reset_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def _apply(_reset_db):
    yield


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture
def token(client):
    _promote_admin(client)
    response = client.post("/api/auth/login", json={"username": "admin", "password": "testpass"})
    assert response.status_code == 200
    return response.json()["access_token"]


def _promote_admin(client) -> None:
    from app.database import SessionLocal
    from app.models import User
    from sqlalchemy import select

    with SessionLocal() as db_session:
        admin = db_session.scalar(select(User).where(User.username == "admin"))
        if admin:
            admin.is_premium = True
            admin.subscription_status = "active"
            db_session.commit()


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


class TestAuth:
    def test_login_ok(self, client):
        response = client.post("/api/auth/login", json={"username": "admin", "password": "testpass"})
        assert response.status_code == 200
        assert response.json()["access_token"]

    def test_login_wrong_password(self, client):
        response = client.post("/api/auth/login", json={"username": "admin", "password": "incorrecta"})
        assert response.status_code == 401

    def test_register_ok(self, client):
        response = client.post(
            "/api/auth/register", json={"username": "nuevo", "password": "secreto123"}
        )
        assert response.status_code == 201
        assert response.json()["access_token"]

    def test_register_duplicate(self, client):
        client.post("/api/auth/register", json={"username": "nuevo", "password": "secreto123"})
        response = client.post(
            "/api/auth/register", json={"username": "nuevo", "password": "secreto123"}
        )
        assert response.status_code == 409

    def test_register_short_password(self, client):
        response = client.post("/api/auth/register", json={"username": "otro", "password": "123"})
        assert response.status_code == 422

    def test_register_user_gets_default_categories(self, client):
        response = client.post(
            "/api/auth/register", json={"username": "nuevo", "password": "secreto123"}
        )
        token = response.json()["access_token"]
        data = client.get("/api/categories", headers=auth(token)).json()
        assert len(data) == 8
        assert {"Comida", "Transporte", "Vivienda"} <= {c["name"] for c in data}

    def test_data_isolated_between_users(self, client):
        admin_token = client.post("/api/auth/login", json={"username": "admin", "password": "testpass"}).json()["access_token"]
        user_token = client.post(
            "/api/auth/register", json={"username": "nuevo", "password": "secreto123"}
        ).json()["access_token"]

        client.post("/api/transactions", headers=auth(admin_token),
                    json={"date": "2026-08-01", "kind": "income", "amount": 500, "description": "admin"})

        admin_rows = client.get("/api/transactions", headers=auth(admin_token)).json()
        user_rows = client.get("/api/transactions", headers=auth(user_token)).json()
        assert len(admin_rows) == 1
        assert len(user_rows) == 0

        user_summary = client.get("/api/summary?year=2026&month=8", headers=auth(user_token)).json()
        assert user_summary["income"] == 0.0

    def test_cant_use_other_user_category(self, client):
        user_token = client.post(
            "/api/auth/register", json={"username": "nuevo", "password": "secreto123"}
        ).json()["access_token"]
        admin_cat = client.get("/api/categories", headers=auth(
            client.post("/api/auth/login", json={"username": "admin", "password": "testpass"}).json()["access_token"]
        )).json()[0]["id"]

        response = client.post("/api/transactions", headers=auth(user_token),
                               json={"date": "2026-08-01", "kind": "expense", "amount": 10,
                                     "description": "ajena", "category_id": admin_cat})
        assert response.status_code == 422

    def test_protected_endpoint_requires_token(self, client):
        assert client.get("/api/transactions").status_code == 401


class TestCategories:
    def test_seeded(self, client, token):
        data = client.get("/api/categories", headers=auth(token)).json()
        assert len(data) >= 8
        names = {c["name"] for c in data}
        assert "Comida" in names

    def test_create_and_duplicate(self, client, token):
        assert client.post("/api/categories", headers=auth(token), json={"name": "Mascotas"}).status_code == 201
        response = client.post("/api/categories", headers=auth(token), json={"name": "Mascotas"})
        assert response.status_code == 409


class TestTransactions:
    def _make(self, client, token, **overrides):
        payload = {
            "date": "2026-08-05",
            "kind": "income",
            "amount": 100.0,
            "description": "pago",
            "category_id": None,
        }
        payload.update(overrides)
        return client.post("/api/transactions", headers=auth(token), json=payload)

    def test_create_list_patch_delete(self, client, token):
        created = self._make(client, token)
        assert created.status_code == 201
        note_id = created.json()["id"]
        assert len(client.get("/api/transactions", headers=auth(token)).json()) == 1

        updated = client.patch(
            f"/api/transactions/{note_id}", headers=auth(token),
            json={"date": "2026-08-06", "kind": "expense", "amount": 25.0, "description": "editado",
                  "category_id": None},
        )
        assert updated.status_code == 200
        assert updated.json()["amount"] == 25.0
        assert updated.json()["kind"] == "expense"

        assert client.delete(f"/api/transactions/{note_id}", headers=auth(token)).status_code == 204
        assert len(client.get("/api/transactions", headers=auth(token)).json()) == 0

    def test_amount_must_be_positive(self, client, token):
        response = self._make(client, token, amount=-10)
        assert response.status_code == 422

    def test_invalid_category_rejected(self, client, token):
        response = self._make(client, token, category_id=9999)
        assert response.status_code == 422


class TestBulk:
    def _make(self, client, token, **overrides):
        payload = {
            "date": "2026-08-05",
            "kind": "income",
            "amount": 100.0,
            "description": "pago",
            "category_id": None,
        }
        payload.update(overrides)
        return client.post("/api/transactions", headers=auth(token), json=payload)

    def _ids(self, client, token):
        return [t["id"] for t in client.get("/api/transactions", headers=auth(token)).json()]

    def test_bulk_delete_own_only(self, client, token):
        self._make(client, token)
        self._make(client, token)
        self._make(client, token)
        ids = self._ids(client, token)
        assert len(ids) == 3

        r = client.post("/api/transactions/bulk-delete", headers=auth(token),
                        json={"ids": ids[:2]})
        assert r.status_code == 200
        assert r.json()["updated"] == 2
        remaining = self._ids(client, token)
        assert len(remaining) == 1
        assert remaining[0] == ids[2]

    def test_bulk_delete_isolated_between_users(self, client, token):
        self._make(client, token)
        admin_ids = self._ids(client, token)
        other_token = client.post(
            "/api/auth/register", json={"username": "otrobulk", "password": "secreto123"}
        ).json()["access_token"]
        self._make(client, other_token)

        # el otro usuario no puede borrar las transacciones del admin
        r = client.post("/api/transactions/bulk-delete", headers=auth(other_token),
                        json={"ids": admin_ids})
        assert r.json()["updated"] == 0
        # las del admin siguen intactas
        assert len(self._ids(client, token)) == len(admin_ids)

    def test_bulk_update_category_and_kind(self, client, token):
        self._make(client, token)
        self._make(client, token)
        ids = self._ids(client, token)
        cats = client.get("/api/categories", headers=auth(token)).json()
        cat_id = cats[0]["id"]

        r = client.patch("/api/transactions/bulk", headers=auth(token),
                         json={"ids": ids, "category_id": cat_id, "kind": "expense"})
        assert r.status_code == 200
        assert r.json()["updated"] == 2

        rows = client.get("/api/transactions", headers=auth(token)).json()
        assert all(t["category_id"] == cat_id for t in rows)
        assert all(t["kind"] == "expense" for t in rows)

    def test_bulk_update_rejects_other_user_category(self, client, token):
        self._make(client, token)
        ids = self._ids(client, token)
        other_token = client.post(
            "/api/auth/register", json={"username": "otrocat", "password": "secreto123"}
        ).json()["access_token"]
        other_cat = client.get("/api/categories", headers=auth(other_token)).json()[0]["id"]
        r = client.patch("/api/transactions/bulk", headers=auth(token),
                         json={"ids": ids, "category_id": other_cat})
        assert r.status_code == 422


class TestSummary:
    def test_summary_math(self, client, token):
        client.post("/api/transactions", headers=auth(token),
                    json={"date": "2026-08-01", "kind": "income", "amount": 1500, "description": "sueldo"})
        client.post("/api/transactions", headers=auth(token),
                    json={"date": "2026-08-02", "kind": "expense", "amount": 200, "description": "alquiler"})
        client.post("/api/transactions", headers=auth(token),
                    json={"date": "2026-07-15", "kind": "expense", "amount": 50, "description": "anterior"})

        summary = client.get("/api/summary?year=2026&month=8", headers=auth(token)).json()
        assert summary["income"] == 1500.0
        assert summary["expense"] == 200.0
        assert summary["balance"] == 1300.0
        assert len(summary["by_category"]) >= 1

    def test_summary_out_of_range_month(self, client, token):
        summary = client.get("/api/summary?year=2026&month=13", headers=auth(token)).json()
        assert summary["income"] == 0.0


class TestImport:
    SAMPLE = (
        "fecha,descripcion,monto,categoria,tipo\n"
        "2026-08-01,Salario agosto,1500.00,Trabajo,ingreso\n"
        "2026-08-02,Supermercado,-85.43,\n"
        "2026-08-05,Farmacia,12.75,Salud,gasto\n"
        "2026-08-08,Cine,-45.00,Ocio,gasto\n"
    )

    def test_import_csv_creates_rows(self, client, token):
        response = client.post(
            "/api/import/csv", headers=auth(token),
            files={"file": ("movimientos.csv", io.BytesIO(self.SAMPLE.encode()), "text/csv")},
        )
        assert response.status_code == 201
        result = response.json()
        assert result["created"] == 4
        assert result["errors"] == []

        rows = client.get("/api/transactions", headers=auth(token)).json()
        assert len(rows) == 4
        summary = client.get("/api/summary?year=2026&month=8", headers=auth(token)).json()
        assert summary["income"] == 1500.0
        assert summary["expense"] == 143.18  # 85.43 + 12.75 + 45.00

    def test_import_semicolon_and_day_first(self, client, token):
        csv_text = "fecha;descripcion;monto\n05/08/2026;compra;-33.00\n"
        response = client.post(
            "/api/import/csv", headers=auth(token),
            files={"file": ("mov.csv", io.BytesIO(csv_text.encode("utf-8-sig")), "text/csv")},
        )
        assert response.status_code == 201
        assert response.json()["created"] == 1
        rows = client.get("/api/transactions", headers=auth(token)).json()
        assert rows[0]["date"] == "2026-08-05"


class TestExport:
    def test_export_csv(self, client, token):
        response = client.get("/api/export/csv?year=2026&month=8", headers=auth(token))
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/csv")
        assert 'attachment; filename="fintrack-2026-8.csv"' in response.headers["content-disposition"]

    def test_export_pdf(self, client, token):
        client.post("/api/transactions", headers=auth(token),
                    json={"date": "2026-08-01", "kind": "income", "amount": 100, "description": "x"})
        response = client.get("/api/export/pdf?year=2026&month=8", headers=auth(token))
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")


class TestHealth:
    def test_health(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["service"] == "fintrack"


class TestPremium:
    def _register_free(self, client, name="free"):
        return client.post(
            "/api/auth/register", json={"username": name, "password": "secreto123"}
        ).json()["access_token"]

    def test_export_blocked_for_free(self, client):
        token = self._register_free(client)
        assert client.get("/api/export/pdf", headers=auth(token)).status_code == 403
        assert client.get("/api/export/csv", headers=auth(token)).status_code == 403

    def test_me_reports_is_premium(self, client, token):
        data = client.get("/api/me", headers=auth(token)).json()
        assert data["is_premium"] is True
        free_token = self._register_free(client, "freeuser")
        free_data = client.get("/api/me", headers=auth(free_token)).json()
        assert free_data["is_premium"] is False

    def test_free_category_limit(self, client):
        from app.plans import FREE_MAX_CATEGORIES
        token = self._register_free(client, "freelimit")
        for name in ["Extra1", "Extra2", "Extra3", "Extra4"]:
            client.post("/api/categories", headers=auth(token), json={"name": name})
        current = len(client.get("/api/categories", headers=auth(token)).json())
        # 8 por defecto + las agregadas; si supera el limite la creacion falla
        r = client.post("/api/categories", headers=auth(token), json={"name": "Demo"})
        if current >= FREE_MAX_CATEGORIES:
            assert r.status_code == 402
        else:
            assert r.status_code == 201
