import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.models import RoomTable

logger = structlog.get_logger("repo.room")


class RoomRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_room(
        self,
        *,
        tenant_id: str,
        created_by: str,
        max_participants: int,
    ) -> RoomTable:
        logger.info(
            "Creating room in DB",
            tenant_id=tenant_id,
            created_by=created_by,
        )

        room = RoomTable(
            tenant_id=tenant_id,
            created_by=created_by,
            status="active",
            max_participants=max_participants,
        )

        self.session.add(room)
        await self.session.commit()
        await self.session.refresh(room)

        logger.info(
            "Room persisted",
            room_id=str(room.id),
            tenant_id=tenant_id,
        )

        return room

    async def get_room(self, room_id: str) -> RoomTable | None:
        stmt = select(RoomTable).where(RoomTable.id == room_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
