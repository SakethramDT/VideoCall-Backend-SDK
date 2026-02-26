from fastapi import APIRouter, Depends
from typing import Dict, Any

from app.api.deps import get_auth_context, get_sdk_config
from app.db.session import get_db_session
from app.repositories.room_repo import RoomRepository
from app.services.room_service import RoomService
from app.core.security.auth_context import AuthContext
from app.core.config.models import VideoSDKConfig
from app.core.security.jwt import VideoJWTService

router = APIRouter(prefix="/rooms", tags=["rooms"])


@router.post("")
async def create_room(
    auth: AuthContext = Depends(get_auth_context),
    config: VideoSDKConfig = Depends(get_sdk_config),
    db=Depends(get_db_session),
):
    repo = RoomRepository(db)
    service = RoomService(repo=repo, config=config)

    room = await service.create_room(auth=auth)

    return {
        "room_id": room.id,
        "status": room.status,
        "max_participants": room.max_participants,
        "created_at": room.created_at,
    }

@router.post("/auth/dev-login")
def dev_login(payload: Dict[str, Any]):
    """
    DEV ONLY endpoint.
    Issues a full-access JWT for local testing.
    """

    required_fields = {"tenant_id", "user_id", "role"}
    missing = required_fields - payload.keys()
    if missing:
        raise ValueError(f"Missing fields: {missing}")

    token = VideoJWTService().issue_token(
        tenant_id=payload["tenant_id"],
        external_user_id=payload["user_id"],
        role=payload["role"],
        permissions=[
            "room:create",
            "room:join",
            "room:leave",
            "ws:connect",
            "media:connect",
        ],
        ttl_seconds=3600,  # 1 hour for dev
    )

    return {
        "access_token": token,
        "token_type": "bearer",
    }