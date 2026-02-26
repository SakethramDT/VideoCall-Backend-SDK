import structlog

from app.repositories.participant_repo import ParticipantRepository
from app.repositories.room_repo import RoomRepository
from app.domain.participant import Participant
from app.core.security.auth_context import AuthContext
from app.core.config.models import VideoSDKConfig
from app.core.security.policies import enforce_permission

logger = structlog.get_logger("service.participant")


class ParticipantService:
    def __init__(
        self,
        *,
        participant_repo: ParticipantRepository,
        room_repo: RoomRepository,
        config: VideoSDKConfig,
    ):
        self.participant_repo = participant_repo
        self.room_repo = room_repo
        self.config = config

    async def join_room(
        self,
        *,
        room_id: str,
        auth: AuthContext,
    ) -> Participant:
        logger.info(
            "Join room requested",
            room_id=room_id,
            user_id=auth.external_user_id,
        )

        enforce_permission(auth.permissions, "room:join")

        room = await self.room_repo.get_room(room_id)
        if not room:
            raise ValueError("Room not found")

        # idempotent join
        existing = await self.participant_repo.get_active_participant(
            room_id=room_id,
            user_id=auth.external_user_id,
        )
        if existing:
            logger.info("User already joined", room_id=room_id)
            return Participant(
                id=str(existing.id),
                room_id=str(existing.room_id),
                tenant_id=existing.tenant_id,
                user_id=existing.user_id,
                role=existing.role,
                joined_at=existing.joined_at,
            )

        active_count = await self.participant_repo.count_active(room_id)
        if active_count >= room.max_participants:
            raise ValueError("Room is full")

        row = await self.participant_repo.join(
            room_id=room_id,
            tenant_id=auth.tenant_id,
            user_id=auth.external_user_id,
            role=auth.role,
        )

        return Participant(
            id=str(row.id),
            room_id=str(row.room_id),
            tenant_id=row.tenant_id,
            user_id=row.user_id,
            role=row.role,
            joined_at=row.joined_at,
        )

    async def leave_room(
        self,
        *,
        room_id: str,
        auth: AuthContext,
    ):
        participant = await self.participant_repo.get_active_participant(
            room_id=room_id,
            user_id=auth.external_user_id,
        )
        if not participant:
            return  # idempotent leave

        await self.participant_repo.leave(str(participant.id))
        logger.info(
            "User left room",
            room_id=room_id,
            user_id=auth.external_user_id,
        )