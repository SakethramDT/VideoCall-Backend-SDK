import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from datetime import datetime

from app.db.models import RoomParticipantTable

logger = structlog.get_logger("repo.participant")


class ParticipantRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def count_active(self, room_id: str) -> int:
        stmt = (
            select(RoomParticipantTable)
            .where(
                RoomParticipantTable.room_id == room_id,
                RoomParticipantTable.left_at.is_(None),
            )
        )
        result = await self.session.execute(stmt)
        return len(result.scalars().all())

    async def get_active_participant(
        self,
        room_id: str,
        user_id: str,
    ):
        stmt = (
            select(RoomParticipantTable)
            .where(
                RoomParticipantTable.room_id == room_id,
                RoomParticipantTable.user_id == user_id,
                RoomParticipantTable.left_at.is_(None),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def join(
        self,
        *,
        room_id: str,
        tenant_id: str,
        user_id: str,
        role: str,
    ) -> RoomParticipantTable:
        participant = RoomParticipantTable(
            room_id=room_id,
            tenant_id=tenant_id,
            user_id=user_id,
            role=role,
        )

        self.session.add(participant)
        await self.session.commit()
        await self.session.refresh(participant)

        logger.info(
            "Participant joined room",
            room_id=str(room_id),
            user_id=user_id,
        )

        return participant

    async def leave(self, participant_id: str):
        stmt = (
            update(RoomParticipantTable)
            .where(RoomParticipantTable.id == participant_id)
            .values(left_at=datetime.utcnow())
        )
        await self.session.execute(stmt)
        await self.session.commit()

        logger.info(
            "Participant left room",
            participant_id=str(participant_id),
        )
        return  
    