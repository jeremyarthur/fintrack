"""Suscripciones Premium: checkout con Stripe y webhooks."""

from datetime import datetime, timezone

import stripe
from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..billing import activate_premium, compute_until_from_interval, expire_premium, refresh_expired_premium
from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..logging_config import get_logger
from ..models import User
from ..schemas import BillingStatusOut, CheckoutIn, CheckoutOut

router = APIRouter(prefix="/billing", tags=["billing"])
logger = get_logger("fintrack.billing")


def _stripe() -> stripe.StripeClient:
    key = get_settings().stripe_secret_key
    if not key:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Los pagos no estan configurados. Contacta al administrador.",
        )
    return stripe.StripeClient(key)


@router.post("/checkout", response_model=CheckoutOut)
def create_checkout(
    payload: CheckoutIn,
    user: User = Depends(get_current_user),
):
    settings = get_settings()
    client = _stripe()
    price_id = (
        settings.stripe_price_id_monthly
        if payload.plan == "monthly"
        else settings.stripe_price_id_yearly
    )
    if not price_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail="Plan no disponible")

    try:
        # Creamos o reutilizamos el customer
        params = {"email": f"{user.username}@fintrack.app", "metadata": {"user_id": str(user.id)}}
        if user.stripe_customer_id:
            customer_id = user.stripe_customer_id
        else:
            customer = client.customers.create(params=params)
            customer_id = customer.id
            user.stripe_customer_id = customer_id

        checkout = client.checkout.sessions.create(
            customer=customer_id,
            line_items=[{"price": price_id, "quantity": 1}],
            mode="subscription",
            success_url=payload.success_url or f"{settings.app_url}/suscripcion?exito=1",
            cancel_url=payload.cancel_url or f"{settings.app_url}/suscripcion?cancelado=1",
            metadata={"user_id": str(user.id), "username": user.username},
        )
        return CheckoutOut(checkout_url=checkout.url)
    except stripe.StripeError as exc:
        logger.error("checkout_error", extra={"user": user.username, "error": str(exc)})
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, detail="Error al iniciar el pago") from exc


@router.get("/status", response_model=BillingStatusOut)
def billing_status(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    refresh_expired_premium(user)
    db.commit()
    return BillingStatusOut(
        is_premium=user.has_premium,
        subscription_status=user.subscription_status,
        premium_until=user.premium_until,
        plan="premium" if user.has_premium else "free",
    )


@router.post("/webhook")
async def stripe_webhook(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    secret = settings.stripe_webhook_secret
    if not secret:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, detail="Webhook no configurado")
    payload = await request.body()
    sig = request.headers.get("stripe-signature")
    try:
        event = stripe.Webhook.construct_event(payload, sig, secret)
    except (ValueError, stripe.SignatureVerificationError):
        return JSONResponse(status_code=400, content={"error": "Firma invalida"})

    event_type = event["type"]
    if event_type == "checkout.session.completed":
        session = event["data"]["object"]
        user_id = int(session.get("metadata", {}).get("user_id", 0) or 0)
        subscription_id = session.get("subscription")
        _grant_premium(db, user_id, subscription_id)
    elif event_type == "customer.subscription.deleted":
        subscription_id = event["data"]["object"].get("id")
        _revoke_premium(db, subscription_id)
    elif event_type == "customer.subscription.updated":
        sub = event["data"]["object"]
        status_now = sub.get("status")
        _sync_subscription_status(db, sub.get("id"), status_now)

    logger.info("stripe_webhook", extra={"event": event_type})
    return JSONResponse(status_code=200, content={"received": True})


def _grant_premium(db: Session, user_id: int, subscription_id: str | None):
    if user_id <= 0:
        return
    user = db.scalar(select(User).where(User.id == user_id))
    if not user:
        logger.warning("webhook_user_missing", extra={"user_id": user_id})
        return
    activate_premium(user, None)  # duracion gestionada por Stripe via status
    if subscription_id:
        user.stripe_subscription_id = subscription_id
    db.commit()


def _revoke_premium(db: Session, subscription_id: str | None):
    if not subscription_id:
        return
    user = db.scalar(select(User).where(User.stripe_subscription_id == subscription_id))
    if user:
        expire_premium(user)
        db.commit()


def _sync_subscription_status(db: Session, subscription_id: str | None, status_now: str):
    if not subscription_id:
        return
    user = db.scalar(select(User).where(User.stripe_subscription_id == subscription_id))
    if user:
        user.subscription_status = status_now
        if status_now == "active":
            user.is_premium = True
        elif status_now in ("canceled", "past_due", "unpaid", "incomplete_expired"):
            if status_now == "canceled":
                user.is_premium = False
        db.commit()
