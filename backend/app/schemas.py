"""Esquemas Pydantic de entrada/salida."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class TokenIn(BaseModel):
    username: str
    password: str


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    is_premium: bool
    subscription_status: str


class CategoryBase(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class CategoryCreate(CategoryBase):
    pass


class CategoryOut(CategoryBase):
    model_config = ConfigDict(from_attributes=True)
    id: int


class TransactionIn(BaseModel):
    date: date
    kind: Literal["income", "expense"]
    amount: float = Field(gt=0, le=10_000_000)
    description: str = Field(default="", max_length=500)
    category_id: int | None = None


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    date: date
    kind: str
    amount: float
    description: str
    category_id: int | None
    created_at: datetime


class CategoryTotal(BaseModel):
    category: str
    kind: str
    total: float
    count: int


class SummaryOut(BaseModel):
    year: int
    month: int
    income: float
    expense: float
    balance: float
    by_category: list[CategoryTotal]


class ImportResult(BaseModel):
    created: int
    errors: list[str]
    year: int | None = None
    month: int | None = None


class CheckoutIn(BaseModel):
    plan: Literal["monthly", "yearly"]
    success_url: str | None = None
    cancel_url: str | None = None


class CheckoutOut(BaseModel):
    checkout_url: str


class BillingStatusOut(BaseModel):
    is_premium: bool
    subscription_status: str
    premium_until: datetime | None = None
    plan: str


class BulkIds(BaseModel):
    ids: list[int] = Field(min_length=1)


class BulkUpdateIn(BaseModel):
    ids: list[int] = Field(min_length=1)
    category_id: int | None = None
    kind: Literal["income", "expense"] | None = None


class BulkResult(BaseModel):
    updated: int = 0
    skipped: int = 0