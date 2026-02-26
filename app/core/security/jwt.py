import time
import structlog
from jose import jwt
from app.core.settings import settings

logger = structlog.get_logger("auth.video_jwt")


class VideoJWTService:
    def __init__(self):
        # Ensure the keys have proper newlines
        self.private_key = settings.video_jwt_private_key.replace("\\n", "\n")
        self.public_key = settings.video_jwt_public_key.replace("\\n", "\n")

    def issue_token(
        self,
        *,
        tenant_id: str,
        external_user_id: str,
        role: str,
        permissions: list[str],
        room_id: str | None = None,
        ttl_seconds: int = 900,
    ) -> str:
        payload = {
            "iss": settings.video_jwt_issuer,
            "sub": external_user_id,
            "tenant_id": tenant_id,
            "role": role,
            "permissions": permissions,
            "exp": int(time.time()) + ttl_seconds,
        }
        if room_id:
            payload["room_id"] = room_id
        token = jwt.encode(
            payload,
            self.private_key,
            algorithm="RS256",
        )

        logger.info(
            "Video JWT issued",
            tenant_id=tenant_id,
            external_user_id=external_user_id,
            room_id=room_id,
            role=role,
            permissions=permissions,
        )

        return token

    def verify_token(self, token: str, *, room_id: str | None = None) -> dict:
        payload = jwt.decode(
            token,
            self.public_key,
            algorithms=["RS256"],
            
            issuer=settings.video_jwt_issuer,
        )
        if room_id and payload.get("room_id") != room_id:
            raise ValueError("Token not valid for this room")
        return payload
