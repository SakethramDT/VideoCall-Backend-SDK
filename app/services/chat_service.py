import hashlib
from datetime import datetime

from app.repositories.chat_repo import ChatRepository
from app.repositories.participant_repo import ParticipantRepository


class ChatService:
    def __init__(
        self,
        *,
        chat_repo: ChatRepository,
        participant_repo: ParticipantRepository,
        max_message_length: int = 2000,
    ):
        self.chat_repo = chat_repo
        self.participant_repo = participant_repo
        self.max_message_length = max_message_length

    async def ensure_room_membership(self, *, room_id: str, user_id: str):
        participant = await self.participant_repo.get_active_participant(room_id, user_id)
        if participant:
            return
        raise PermissionError("User is not an active participant in this room")

    async def save_message(
        self,
        *,
        tenant_id: str,
        room_id: str,
        user_id: str,
        sender_name: str | None,
        text: str,
        client_message_id: str | None,
        metadata: dict | None = None,
    ) -> dict:
        normalized_text = (text or "").strip()
        if not normalized_text:
            raise ValueError("Message text is required")
        if len(normalized_text) > self.max_message_length:
            raise ValueError(f"Message length exceeds {self.max_message_length}")

        msg_id = (client_message_id or "").strip()
        if not msg_id:
            fingerprint = hashlib.sha256(
                f"{room_id}:{user_id}:{normalized_text}:{datetime.utcnow().timestamp()}".encode("utf-8")
            ).hexdigest()
            msg_id = f"msg-{fingerprint[:20]}"

        existing = await self.chat_repo.get_by_client_message_id(
            room_id=room_id,
            sender_user_id=user_id,
            client_message_id=msg_id,
        )
        if existing:
            return self.serialize(existing)

        row = await self.chat_repo.create_message(
            tenant_id=tenant_id,
            room_id=room_id,
            sender_user_id=user_id,
            sender_name=sender_name,
            message_type="text",
            body=normalized_text,
            client_message_id=msg_id,
            metadata_json=metadata or {},
        )
        return self.serialize(row)

    async def get_history(
        self,
        *,
        tenant_id: str,
        room_id: str,
        before: str | None,
        limit: int,
    ) -> list[dict]:
        before_dt = None
        if before:
            before_dt = datetime.fromisoformat(before.replace("Z", "+00:00"))

        rows = await self.chat_repo.list_messages(
            tenant_id=tenant_id,
            room_id=room_id,
            before_ts=before_dt,
            limit=limit,
        )
        return [self.serialize(row) for row in rows]

    @staticmethod
    def serialize(row) -> dict:
        return {
            "id": str(row.id),
            "tenant_id": row.tenant_id,
            "room_id": str(row.room_id),
            "sender_user_id": row.sender_user_id,
            "sender_name": row.sender_name,
            "message_type": row.message_type,
            "text": row.body,
            "client_message_id": row.client_message_id,
            "metadata": row.metadata_json or {},
            "created_at": row.created_at.isoformat() if row.created_at else None,
        }
