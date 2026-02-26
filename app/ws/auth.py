import structlog
from jose import JWTError

from app.core.security.jwt import VideoJWTService

logger = structlog.get_logger("ws.auth")


class WebSocketAuthError(Exception):
    pass


def authenticate_ws(token: str) -> dict:
    """
    Validate Video SDK JWT for WebSocket connections.
    """
    try:
        payload = VideoJWTService().verify_token(token)
    except JWTError:
        logger.warning("Invalid WS token")
        raise WebSocketAuthError("Invalid token")

    logger.info(
        "WebSocket authenticated",
        tenant_id=payload.get("tenant_id"),
        user_id=payload.get("sub"),
    )

    return payload

