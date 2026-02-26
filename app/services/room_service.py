import structlog
from datetime import datetime

from app.domain.room import Room
from app.repositories.room_repo import RoomRepository
from app.core.security.auth_context import AuthContext
from app.core.config.models import VideoSDKConfig
from app.core.security.policies import enforce_permission

logger = structlog.get_logger("service.room")


class RoomService:
    def __init__(
        self,
        *,
        repo: RoomRepository,
        config: VideoSDKConfig,
    ):
        self.repo = repo
        self.config = config

    async def create_room(
        self,
        *,
        auth: AuthContext,
    ) -> Room:
        logger.info(
            "Create room requested",
            tenant_id=auth.tenant_id,
            user_id=auth.external_user_id,
        )

        # permission check
        enforce_permission(auth.permissions, "room:create")

        # config enforcement
        room_cfg = self.config.room_config
        max_participants = (
            room_cfg.max_participants
            if room_cfg
            else self.config.tenant_config.limits.max_participants_per_room
        )

        logger.debug(
            "Room config resolved",
            max_participants=max_participants,
        )

        room_row = await self.repo.create_room(
            tenant_id=auth.tenant_id,
            created_by=auth.external_user_id,
            max_participants=max_participants,
        )

        logger.info(
            "Room created",
            room_id=str(room_row.id),
            tenant_id=auth.tenant_id,
        )

        return Room(
            id=str(room_row.id),
            tenant_id=room_row.tenant_id,
            created_by=room_row.created_by,
            status=room_row.status,
            max_participants=room_row.max_participants,
            created_at=room_row.created_at,
        )
