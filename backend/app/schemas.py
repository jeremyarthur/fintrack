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