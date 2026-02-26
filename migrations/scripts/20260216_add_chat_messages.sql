-- Adds durable chat storage for room messaging.
-- Safe to run multiple times.

CREATE TABLE IF NOT EXISTS chat_messages (
    id UUID PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    room_id UUID NOT NULL REFERENCES rooms(id) ON DELETE CASCADE,
    sender_user_id TEXT NOT NULL,
    sender_name TEXT NULL,
    message_type TEXT NOT NULL DEFAULT 'text',
    body TEXT NOT NULL,
    client_message_id TEXT NOT NULL,
    metadata_json JSONB NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    deleted_at TIMESTAMPTZ NULL
);

CREATE INDEX IF NOT EXISTS ix_chat_messages_room_created
    ON chat_messages (room_id, created_at);

CREATE INDEX IF NOT EXISTS ix_chat_messages_tenant_room_created
    ON chat_messages (tenant_id, room_id, created_at);

CREATE UNIQUE INDEX IF NOT EXISTS uq_chat_messages_room_sender_client
    ON chat_messages (room_id, sender_user_id, client_message_id);

CREATE INDEX IF NOT EXISTS ix_chat_messages_tenant_id
    ON chat_messages (tenant_id);

CREATE INDEX IF NOT EXISTS ix_chat_messages_room_id
    ON chat_messages (room_id);

CREATE INDEX IF NOT EXISTS ix_chat_messages_sender_user_id
    ON chat_messages (sender_user_id);

CREATE INDEX IF NOT EXISTS ix_chat_messages_created_at
    ON chat_messages (created_at);
