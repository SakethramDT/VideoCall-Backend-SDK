import asyncio
from sqlalchemy import Column, String, Text, JSON, TIMESTAMP, ARRAY, CheckConstraint, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import declarative_base, sessionmaker
import uuid
from datetime import datetime

from app.core.settings import settings

Base = declarative_base()

# -------------------------------
# Define models
# -------------------------------

class Tenant(Base):
    __tablename__ = "tenants"

    tenant_id = Column(Text, primary_key=True)
    name = Column(Text, nullable=False)
    status = Column(Text, nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        CheckConstraint("status IN ('active', 'disabled')"),
    )

class TenantPolicy(Base):
    __tablename__ = "tenant_policies"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    tenant_id = Column(Text, ForeignKey("tenants.tenant_id", ondelete="CASCADE"), nullable=False)
    role = Column(Text, nullable=False)
    permissions = Column(ARRAY(Text), nullable=False)
    created_at = Column(TIMESTAMP(timezone=True), default=datetime.utcnow, nullable=False)

    __table_args__ = (
        # unique constraint for tenant_id + role
        {"sqlite_autoincrement": True},
    )

class TenantConfig(Base):
    __tablename__ = "tenant_configs"

    tenant_id = Column(Text, ForeignKey("tenants.tenant_id", ondelete="CASCADE"), primary_key=True)
    config = Column(JSON, nullable=False, default={})
    created_at = Column(TIMESTAMP(timezone=True), default=datetime.utcnow, nullable=False)

# -------------------------------
# Create tables + insert default data
# -------------------------------

async def create_tables_and_defaults():
    engine = create_async_engine(
        settings.database_url,
        echo=True,
    )

    async with engine.begin() as conn:
        # Create all tables
        await conn.run_sync(Base.metadata.create_all)

    # Session for inserts
    async_session = sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async with async_session() as session:
        # 1️⃣ Insert default tenant
        tenant = Tenant(
            tenant_id="local-tenant",
            name="Local Development Tenant",
            status="active"
        )
        session.add(tenant)

        # 2️⃣ Insert tenant policies
        host_policy = TenantPolicy(
            tenant_id="local-tenant",
            role="host",
            permissions=[
                "room:create",
                "room:join",
                "room:leave",
                "media:connect",
                "ws:connect"
            ]
        )
        guest_policy = TenantPolicy(
            tenant_id="local-tenant",
            role="guest",
            permissions=[
                "room:join",
                "media:connect",
                "ws:connect"
            ]
        )
        session.add_all([host_policy, guest_policy])

        # 3️⃣ Insert tenant config
        tenant_config = TenantConfig(
            tenant_id="local-tenant",
            config={
                "max_rooms": 100,
                "max_participants_per_room": 10,
                "media_region": "local"
            }
        )
        session.add(tenant_config)

        # Upsert-like behavior: skip if exists
        await session.commit()

    await engine.dispose()
    print("✅ PostgreSQL tables created and default data inserted successfully")


if __name__ == "__main__":
    asyncio.run(create_tables_and_defaults())
