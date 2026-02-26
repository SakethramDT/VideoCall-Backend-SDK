import time
import hmac
import hashlib
import base64
import structlog

from app.core.settings import settings

logger = structlog.get_logger("turn")


class TurnService:
    """
    Issues short-lived TURN credentials using TURN REST API mechanism.
    """

    def generate_credentials(
        self,
        *,
        user_id: str,
        room_id: str,
    ) -> dict:
        """
        Generate TURN username & password.
        """

        expiry = int(time.time()) + settings.turn_ttl_seconds

        # TURN username format: <expiry>:<user_id>:<room_id>
        username = f"{expiry}:{user_id}:{room_id}"

        # HMAC-SHA1(username, secret)
        digest = hmac.new(
            settings.turn_username_secret.encode(),
            username.encode(),
            hashlib.sha1,
        ).digest()

        password = base64.b64encode(digest).decode()

        logger.info(
            "TURN credentials issued",
            user_id=user_id,
            room_id=room_id,
            expires_at=expiry,
        )

        return {
            "urls": [settings.turn_url],
            "username": username,
            "credential": password,
        }
