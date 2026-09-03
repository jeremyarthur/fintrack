"""Logica de suscripciones premium (Stripe)."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .config import get_settings
from .models import User


def activate_premium(user: User, until: datetime | None = None):
    user.is_premium = True
    user.premium_until = until
    user.subscription_status = "active"


def expire_premium(user: User):
    user.is_premium = False
    user.premium_until = None
    user.subscription_status = "canceled"


def refresh_expired_premium(user: User) -> bool:
    """Devuelve True si el premium seguia vigente; si expiro, lo desactiva."""
    if user.is_premium and user.premium_until and user.premium_until <= datetime.now(timezone.utc):
        expire_premium(user)
        return False
    return user.is_premium


def compute_until_from_interval(interval: str, interval_count: int) -> datetime:
    now = datetime.now(timezone.utc)
    if interval == "year":
        return now + timedelta(days=365 * interval_count)
    return now + timedelta(days=30 * interval_count)
