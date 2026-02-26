from fastapi import APIRouter, Depends

from app.api.deps import get_auth_context, get_sdk_config
from app.db.session import get_db_session
from app.repositories.participant_repo import ParticipantRepository
from app.repositories.room_repo import RoomRepository
from app.services.participant_service import ParticipantService
from app.core.security.auth_context import AuthContext
from app.core.config.models import VideoSDKConfig
from app.core.security.jwt import VideoJWTService
router = APIRouter(prefix="/rooms", tags=["participants"])

@router.post("/{room_id}/join")
async def join_room(
    room_id: str,
    auth: AuthContext = Depends(get_auth_context),
    config: VideoSDKConfig = Depends(get_sdk_config),
    db=Depends(get_db_session),
):
    service = ParticipantService(
        participant_repo=ParticipantRepository(db),
        room_repo=RoomRepository(db),
        config=config,
    )

    participant = await service.join_room(
        room_id=room_id,
        auth=auth,
    )
    ttl_seconds = (
        config.session_config.token_ttl_seconds
        if config.session_config
        else 3600
    )
    # 🔐 Issue ROOM-SCOPED WebSocket token
    ws_token = VideoJWTService().issue_token(
        tenant_id=auth.tenant_id,
        external_user_id=auth.external_user_id,
        role=auth.role,
        room_id=room_id,
        permissions=[
            "ws:connect",
            "media:connect",
            "room:create",
            "room:join",
        ],
        ttl_seconds=ttl_seconds,
    )

    return {
        "participant_id": participant.id,
        "joined_at": participant.joined_at,
        "ws_token": ws_token,  
    }


@router.post("/{room_id}/leave")
async def leave_room(
    room_id: str,
    auth: AuthContext = Depends(get_auth_context),
    config: VideoSDKConfig = Depends(get_sdk_config),
    db=Depends(get_db_session),
):
    service = ParticipantService(
        participant_repo=ParticipantRepository(db),
        room_repo=RoomRepository(db),
        config=config,
    )

    await service.leave_room(
        room_id=room_id,
        auth=auth,
    )

    return {"status": "left"}
