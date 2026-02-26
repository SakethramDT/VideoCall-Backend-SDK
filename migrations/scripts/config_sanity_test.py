from app.core.config.models import (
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
from app.core.config.resolver import ConfigResolver

global_cfg = GlobalConfig(
    environment="development",
    region_routing=GlobalRegionRoutingConfig(
        strategy="geo_latency",
        allowed_regions=["ap-south-1"],
        default_region="ap-south-1",
    ),
    security=GlobalSecurityConfig(
        strict_validation=True,
        rate_limits=RateLimitConfig(api_rps=100, ws_connections=1000),
    ),
    observability=ObservabilityConfig(),
)

tenant_cfg = TenantConfig(
    tenant_id="tenant_1",
    auth=TenantAuthConfig(
        mode="external",
        external=ExternalAuthConfig(
            jwt=ExternalJWTAuthConfig(
                verification="jwks",
                jwt=JWKSConfig(jwks_url="https://example.com/jwks.json"),
            )
        ),
    ),
    policy=PolicyConfig(
        default_role="participant",
        role_permissions={"participant": ["room:join"]},
    ),
    limits=TenantLimitsConfig(
        max_rooms_per_day=100,
        max_concurrent_rooms=10,
        max_participants_per_room=5,
        max_room_duration_seconds=3600,
    ),
)

resolver = ConfigResolver(
    global_config=global_cfg,
    tenant_config=tenant_cfg,
)

final_cfg = resolver.resolve(
    room_config=None,
    session_config=None,
    request_overrides=None,
)

print("Config resolved OK:", final_cfg.version)
