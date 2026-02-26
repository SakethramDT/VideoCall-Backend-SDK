import structlog
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.db.models import MediaNodeTable, RoomMediaBindingTable

logger = structlog.get_logger("repo.media")


class MediaRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_healthy_nodes(self, region: str):
        stmt = (
            select(MediaNodeTable)
            .where(
                MediaNodeTable.region == region,
                MediaNodeTable.healthy.is_(True),
            )
        )
        result = await self.session.execute(stmt)
        return result.scalars().all()

    async def bind_room(
        self,
        *,
        room_id: str,
        media_node_id: str,
    ):
        binding = RoomMediaBindingTable(
            room_id=room_id,
            media_node_id=media_node_id,
        )
        self.session.add(binding)
        await self.session.commit()

        logger.info(
            "Room bound to media node",
            room_id=str(room_id),
            media_node_id=str(media_node_id),
        )

    async def get_binding(self, room_id: str):
        stmt = select(RoomMediaBindingTable).where(
            RoomMediaBindingTable.room_id == room_id
        )
        
        result = await self.session.execute(stmt)
        logger.info(
            "Fetched room-media binding",
            room_id=str(room_id),
        )
        return result.scalar_one_or_none()
