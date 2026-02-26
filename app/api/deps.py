from fastapi import Depends, Header, HTTPException
import yaml

from app.core.config.models import (
    AppConfig,
    ExternalAuthConfig,
    ExternalJWTAuthConfig,
    GlobalConfig,
    JWKSConfig,
    PolicyConfig,
    TenantAuthConfig,
    TenantConfig,
    TenantLimitsConfig,
    VideoSDKConfig,
)
from app.core.config.resolver import ConfigResolver
from app.core.security.auth_context import AuthContext
from app.core.security.external_auth import ExternalAuthService
from app.core.security.jwt import VideoJWTService
from app.core.settings import settings


# ---------------------------------------------------------
# Load global SDK config from YAML
# ---------------------------------------------------------
def load_global_config() -> GlobalConfig:
    with open("config.yaml") as f:
        data = yaml.safe_load(f)
    return GlobalConfig(**data["global_config"])


# ---------------------------------------------------------
# Load tenant config programmatically (minimal working)
# ---------------------------------------------------------
def load_tenant_config(x_tenant_id: str) -> TenantConfig:
    return TenantConfig(
        tenant_id=x_tenant_id,
        auth=TenantAuthConfig(
            mode="external",
            external=ExternalAuthConfig(
                type="jwt",
                jwt=ExternalJWTAuthConfig(
                    verification="shared_secret",
                    jwt=JWKSConfig(
                        jwks_url=None,
                        issuer="video-sdk",
                    ),
                ),
            ),
        ),
        policy=PolicyConfig(
            default_role="user",
            role_permissions={
                "user": ["room:create", "room:join", "ws:connect", "media:connect"],
                "admin": ["room:create", "room:join", "room:delete", "ws:connect", "media:connect"],
            },
        ),
        limits=TenantLimitsConfig(
            max_rooms_per_day=10,
            max_concurrent_rooms=5,
            max_participants_per_room=50,
            max_room_duration_seconds=3600,
        ),
    )


# ---------------------------------------------------------
# Load optional app config
# ---------------------------------------------------------
def load_app_config(x_app_id: str | None) -> AppConfig | None:
    return None


# ---------------------------------------------------------
# Resolve final SDK config
# ---------------------------------------------------------
def get_sdk_config(
    x_tenant_id: str = Header(..., alias="X-Tenant-Id"),
    x_app_id: str | None = Header(None, alias="X-App-Id"),
) -> VideoSDKConfig:
    global_config = load_global_config()
    tenant_config = load_tenant_config(x_tenant_id)
    app_config = load_app_config(x_app_id)

    resolver = ConfigResolver(
        global_config=global_config,
        tenant_config=tenant_config,
        app_config=app_config,
    )

    final_config = resolver.resolve(
        room_config=None,
        session_config=None,
        request_overrides=None,
    )

    return final_config


# ---------------------------------------------------------
# Auth context dependency
# ---------------------------------------------------------
async def get_auth_context(
    sdk_config=Depends(get_sdk_config),
    authorization: str | None = Header(default=None),
    x_dev_user_id: str | None = Header(default=None, alias="X-Dev-User-Id"),
) -> AuthContext:
    """
    Auth resolver.
    - DEV: bypass external auth and resolve a stable dev identity.
    - PROD: verify via external provider (JWKS, etc.).
    """

    role = sdk_config.tenant_config.policy.default_role
    permissions = sdk_config.tenant_config.policy.role_permissions[role]

    # DEV mode: keep identity stable for REST + WS by reading bearer token subject.
    if settings.auth_disabled:
        resolved_user_id = None

        if authorization and authorization.startswith("Bearer "):
            token = authorization.replace("Bearer ", "")
            try:
                payload = VideoJWTService().verify_token(token)
                resolved_user_id = payload.get("sub")
            except Exception:
                resolved_user_id = None

        return AuthContext(
            tenant_id=sdk_config.tenant_config.tenant_id,
            external_user_id=resolved_user_id or x_dev_user_id or "dev-local-user",
            role=role,
            permissions=permissions,
        )

    # PROD mode: strict auth.
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid Authorization header")

    token = authorization.replace("Bearer ", "")

    external_auth = ExternalAuthService(sdk_config.tenant_config)
    external_user_id = external_auth.verify_token(token)

    if not external_user_id:
        raise HTTPException(status_code=401, detail="Invalid token")

    return AuthContext(
        tenant_id=sdk_config.tenant_config.tenant_id,
        external_user_id=external_user_id,
        role=role,
        permissions=permissions,
    )
