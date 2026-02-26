import structlog
from datetime import datetime
from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ChatMessageTable

logger = structlog.get_logger("repo.chat")


class ChatRepository:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_message(
        self,
        *,
        tenant_id: str,
        room_id: str,
        sender_user_id: str,
        sender_name: str | None,
        message_type: str,
        body: str,
        client_message_id: str,
        metadata_json: dict | None = None,
    ) -> ChatMessageTable:
        row = ChatMessageTable(
            tenant_id=tenant_id,
            room_id=room_id,
            sender_user_id=sender_user_id,
            sender_name=sender_name,
            message_type=message_type,
            body=body,
            client_message_id=client_message_id,
            metadata_json=metadata_json or {},
        )
        self.session.add(row)
        await self.session.commit()
        await self.session.refresh(row)
        return row

    async def get_by_client_message_id(
        self,
        *,
        room_id: str,
        sender_user_id: str,
        client_message_id: str,
    ) -> ChatMessageTable | None:
        stmt = (
            select(ChatMessageTable)
            .where(
                ChatMessageTable.room_id == room_id,
                ChatMessageTable.sender_user_id == sender_user_id,
                ChatMessageTable.client_message_id == client_message_id,
            )
            .limit(1)
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def list_messages(
        self,
        *,
        tenant_id: str,
        room_id: str,
        before_ts: datetime | None = None,
        limit: int = 50,
    ) -> list[ChatMessageTable]:
        stmt = select(ChatMessageTable).where(
            and_(
                ChatMessageTable.tenant_id == tenant_id,
                ChatMessageTable.room_id == room_id,
                ChatMessageTable.deleted_at.is_(None),
            )
        )
        if before_ts:
            stmt = stmt.where(ChatMessageTable.created_at < before_ts)

        stmt = stmt.order_by(ChatMessageTable.created_at.desc()).limit(limit)
        result = await self.session.execute(stmt)
        rows = result.scalars().all()
        rows.reverse()
        return rows
