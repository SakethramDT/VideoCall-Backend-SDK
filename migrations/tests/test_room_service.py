# tests/integration/test_room_service.py

import pytest
from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.room_service import RoomService
from app.repositories.room_repo import RoomRepository
from app.core.security.auth_context import AuthContext
from app.core.config.models import (
    VideoSDKConfig,
    GlobalConfig,
    GlobalRegionRoutingConfig,
    GlobalSecurityConfig,
    RateLimitConfig,
    ObservabilityConfig,
    TenantConfig,
    TenantAuthConfig,
    ExternalAuthConfig,
    ExternalJWTAuthConfig,
    JWKSConfig,
    PolicyConfig,
    TenantLimitsConfig,
)

# ------------------------------------------------------
# Pytest marker
# ------------------------------------------------------

pytestmark = pytest.mark.asyncio


# ------------------------------------------------------
# Helper: create resolved SDK config
# ------------------------------------------------------

def build_test_sdk_config() -> VideoSDKConfig:
    global_config = GlobalConfig(
        environment="test",
        region_routing=GlobalRegionRoutingConfig(
            strategy="geo_latency",
            allowed_regions=["ap-south-1"],
            default_region="ap-south-1",
        ),
        security=GlobalSecurityConfig(
            strict_validation=True,
            rate_limits=RateLimitConfig(
                api_rps=100,
                ws_connections=1000,
            ),
        ),
        observability=ObservabilityConfig(),
    )

    tenant_config = TenantConfig(
        tenant_id="tenant_test",
        auth=TenantAuthConfig(
            mode="external",
            external=ExternalAuthConfig(
                jwt=ExternalJWTAuthConfig(
                    verification="jwks",
                    jwt=JWKSConfig(
                        jwks_url="https://example.com/jwks.json"
                    ),
                )
            ),
        ),
        policy=PolicyConfig(
            default_role="host",
            role_permissions={
                "host": ["room:create"],
            },
        ),
        limits=TenantLimitsConfig(
            max_rooms_per_day=100,
            max_concurrent_rooms=10,
            max_participants_per_room=5,
            max_room_duration_seconds=3600,
        ),
    )

    return VideoSDKConfig(
        version="1.0.0",
        global_config=global_config,
        tenant_config=tenant_config,
        app_config=None,
        room_config=None,
        session_config=None,
        request_overrides=None,
    )


# ------------------------------------------------------
# Helper: mock auth context
# ------------------------------------------------------

def build_auth_context() -> AuthContext:
    return AuthContext(
        tenant_id="tenant_test",
        external_user_id="user_123",
        role="host",
        permissions=["room:create"],
    )


# ------------------------------------------------------
# Test: create room success
# ------------------------------------------------------

async def test_create_room_success(db_session: AsyncSession):
    """
    Verify that a room is created successfully
    when config and permissions are valid.
    """

    sdk_config = build_test_sdk_config()
    auth = build_auth_context()

    repo = RoomRepository(db_session)
    service = RoomService(
        repo=repo,
        config=sdk_config,
    )

    room = await service.create_room(auth=auth)

    assert room.id is not None
    assert room.tenant_id == "tenant_test"
    assert room.created_by == "user_123"
    assert room.status == "active"
    assert room.max_participants == 5
    assert isinstance(room.created_at, datetime)


# ------------------------------------------------------
# Test: permission denied
# ------------------------------------------------------

async def test_create_room_permission_denied(db_session: AsyncSession):
    """
    Verify room creation fails if permission is missing.
    """

    sdk_config = build_test_sdk_config()

    auth = AuthContext(
        tenant_id="tenant_test",
        external_user_id="user_123",
        role="viewer",
        permissions=[],  # ❌ no permission
    )

    repo = RoomRepository(db_session)
    service = RoomService(
        repo=repo,
        config=sdk_config,
    )

    with pytest.raises(PermissionError):
        await service.create_room(auth=auth)
