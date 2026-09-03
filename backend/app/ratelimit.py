"""Rate limiting compartido (evita importacion circular con main)."""

from fastapi import Request
from fastapi.responses import JSONResponse
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from .logging_config import get_logger

logger = get_logger("fintrack.ratelimit")

limiter = Limiter(key_func=get_remote_address)

# Desactivado por defecto; se habilita en produccion desde main (lifespan).
limiter.enabled = False


async def rate_limit_exceeded_handler(request: Request, exc: RateLimitExceeded):
    logger.warning(
        "rate_limit_exceeded",
        extra={"ip": request.client.host if request.client else None, "path": request.url.path},
    )
    return JSONResponse(
        status_code=429,
        content={"detail": "Demasiadas peticiones. Intenta de nuevo mas tarde."},
    )
