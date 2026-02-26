# app/db/models.py

from sqlalchemy.orm import declarative_base
from sqlalchemy import Column, String, Integer, TIMESTAMP, text, ForeignKey,Boolean, JSON, Index
from sqlalchemy.dialects.postgresql import UUID
import uuid

Base = declarative_base()


class RoomTable(Base):
    __tablename__ = "rooms"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    tenant_id = Column(String, nullable=False, index=True)
    created_by = Column(String, nullable=False)

    status = Column(
        String,
        nullable=False,
        server_default="active",
    )

    max_participants = Column(Integer, nullable=False)

    created_at = Column(
        TIMESTAMP(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )

    ended_at = Column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )

class RoomParticipantTable(Base):
    __tablename__ = "room_participants"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    room_id = Column(
        UUID(as_uuid=True),
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    tenant_id = Column(String, nullable=False, index=True)
    user_id = Column(String, nullable=False)

    role = Column(String, nullable=False)

    joined_at = Column(
        TIMESTAMP(timezone=True),
        server_default=text("now()"),
        nullable=False,
    )

    left_at = Column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )


class MediaNodeTable(Base):
    __tablename__ = "media_nodes"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    region = Column(String, nullable=False, index=True)
    url = Column(String, nullable=False)  # wss://sfu-1.example.com

    capacity = Column(Integer, nullable=False)
    current_load = Column(Integer, nullable=False, default=0)

    healthy = Column(Boolean, default=True)
    last_heartbeat = Column(TIMESTAMP(timezone=True))


class RoomMediaBindingTable(Base):
    __tablename__ = "room_media_bindings"

    room_id = Column(
        UUID(as_uuid=True),
        ForeignKey("rooms.id", ondelete="CASCADE"),
        primary_key=True,
    )

    media_node_id = Column(
        UUID(as_uuid=True),
        ForeignKey("media_nodes.id"),
        nullable=False,
    )

    bound_at = Column(
        TIMESTAMP(timezone=True),
        server_default=text("now()"),
    )


class ChatMessageTable(Base):
    __tablename__ = "chat_messages"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )

    tenant_id = Column(String, nullable=False, index=True)
    room_id = Column(
        UUID(as_uuid=True),
        ForeignKey("rooms.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    sender_user_id = Column(String, nullable=False, index=True)
    sender_name = Column(String, nullable=True)
    message_type = Column(String, nullable=False, server_default="text")
    body = Column(String, nullable=False)
    client_message_id = Column(String, nullable=False)
    metadata_json = Column(JSON, nullable=True)
    created_at = Column(
        TIMESTAMP(timezone=True),
        server_default=text("now()"),
        nullable=False,
        index=True,
    )
    deleted_at = Column(
        TIMESTAMP(timezone=True),
        nullable=True,
    )

    __table_args__ = (
        Index("ix_chat_messages_room_created", "room_id", "created_at"),
        Index("ix_chat_messages_tenant_room_created", "tenant_id", "room_id", "created_at"),
        Index("uq_chat_messages_room_sender_client", "room_id", "sender_user_id", "client_message_id", unique=True),
    )
