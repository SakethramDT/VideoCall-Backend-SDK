# app/core/config/models.py

from enum import Enum
from typing import List, Dict, Optional

from pydantic import BaseModel, Field, AnyHttpUrl, ConfigDict, HttpUrl




# =========================================================
# Enums (avoid magic strings everywhere)
# =========================================================

class Environment(str, Enum):
    development = "development"
    staging = "staging"
    production = "production"


class RegionStrategy(str, Enum):
    geo_latency = "geo_latency"
    fixed = "fixed"


class AuthMode(str, Enum):
    external = "external"


class JWTVerificationMode(str, Enum):
    jwks = "jwks"
    shared_secret = "shared_secret"


class VideoQuality(str, Enum):
    p180 = "180p"
    p360 = "360p"
    p480 = "480p"
    p720 = "720p"
    p1080 = "1080p"


# =========================================================
# Global / SDK-level Config
# =========================================================

class RateLimitConfig(BaseModel):
    api_rps: int = Field(gt=0)
    ws_connections: int = Field(gt=0)

    model_config = ConfigDict(extra="forbid")


class GlobalSecurityConfig(BaseModel):
    strict_validation: bool = True
    clock_skew_seconds: int = Field(default=30, ge=0)
    rate_limits: RateLimitConfig

    model_config = ConfigDict(extra="forbid")


class GlobalRegionRoutingConfig(BaseModel):
    strategy: RegionStrategy
    allowed_regions: List[str]
    default_region: str
    cross_region_failover: bool = True

    model_config = ConfigDict(extra="forbid")


class ObservabilityConfig(BaseModel):
    log_level: str = "INFO"
    metrics_enabled: bool = True
    tracing_enabled: bool = True

    model_config = ConfigDict(extra="forbid")


class GlobalConfig(BaseModel):
    environment: Environment
    region_routing: GlobalRegionRoutingConfig
    security: GlobalSecurityConfig
    observability: ObservabilityConfig

    model_config = ConfigDict(extra="forbid")


# =========================================================
# Tenant-level Config (Integrator)
# =========================================================

class JWKSConfig(BaseModel):
    jwks_url: Optional[HttpUrl] = None 
    issuer: Optional[str] = None
    audience: Optional[str] = None

    model_config = ConfigDict(extra="forbid")


class ExternalJWTAuthConfig(BaseModel):
    verification: JWTVerificationMode
    jwt: JWKSConfig

    model_config = ConfigDict(extra="forbid")


class ExternalAuthConfig(BaseModel):
    type: str = "jwt"
    jwt: ExternalJWTAuthConfig

    model_config = ConfigDict(extra="forbid")


class TenantAuthConfig(BaseModel):
    mode: AuthMode
    external: ExternalAuthConfig

    model_config = ConfigDict(extra="forbid")


class PolicyConfig(BaseModel):
    default_role: str
    role_permissions: Dict[str, List[str]]

    model_config = ConfigDict(extra="forbid")


class TenantLimitsConfig(BaseModel):
    max_rooms_per_day: int = Field(gt=0)
    max_concurrent_rooms: int = Field(gt=0)
    max_participants_per_room: int = Field(gt=0)
    max_room_duration_seconds: int = Field(gt=0)

    model_config = ConfigDict(extra="forbid")


class WebhookRetryPolicy(BaseModel):
    max_attempts: int = Field(ge=0)
    backoff_seconds: List[int]

    model_config = ConfigDict(extra="forbid")


class WebhookConfig(BaseModel):
    enabled: bool
    endpoint: Optional[AnyHttpUrl] = None
    signing_secret: Optional[str] = None
    events: List[str] = []
    retry_policy: Optional[WebhookRetryPolicy] = None

    model_config = ConfigDict(extra="forbid")


class TenantConfig(BaseModel):
    tenant_id: str
    auth: TenantAuthConfig
    policy: PolicyConfig
    limits: TenantLimitsConfig
    webhooks: Optional[WebhookConfig] = None

    model_config = ConfigDict(extra="forbid")


# =========================================================
# App-level Config
# =========================================================

class SimulcastConfig(BaseModel):
    enabled: bool
    layers: List[VideoQuality]

    model_config = ConfigDict(extra="forbid")


class ScreenShareConfig(BaseModel):
    enabled: bool
    max_resolution: VideoQuality = VideoQuality.p1080

    model_config = ConfigDict(extra="forbid")


class MediaDefaultsConfig(BaseModel):
    default_audio: bool = True
    default_video: bool = True
    default_video_quality: VideoQuality
    simulcast: SimulcastConfig
    screen_share: ScreenShareConfig

    model_config = ConfigDict(extra="forbid")


class RecordingStorageConfig(BaseModel):
    provider: str
    bucket: str
    retention_days: int = Field(gt=0)

    model_config = ConfigDict(extra="forbid")


class RecordingConfig(BaseModel):
    enabled: bool
    auto_record_on_start: bool = False
    storage: Optional[RecordingStorageConfig] = None

    model_config = ConfigDict(extra="forbid")


class AppConfig(BaseModel):
    app_id: str
    media: MediaDefaultsConfig
    recording: RecordingConfig

    model_config = ConfigDict(extra="forbid")


# =========================================================
# Room-level Config (frozen per call)
# =========================================================

class E2EEConfig(BaseModel):
    enabled: bool
    mode: str = "optional"

    model_config = ConfigDict(extra="forbid")


class RoomMediaConfig(BaseModel):
    audio: bool = True
    video: bool = True
    screen_share: bool = True
    e2ee: E2EEConfig

    model_config = ConfigDict(extra="forbid")


class RoomPermissionConfig(BaseModel):
    allow_guests: bool = False
    allow_unmute_self: bool = True
    allow_recording: bool = False

    model_config = ConfigDict(extra="forbid")


class RoomRegionConfig(BaseModel):
    preferred: Optional[str] = None
    locked: bool = False

    model_config = ConfigDict(extra="forbid")


class RoomConfig(BaseModel):
    room_type: str
    visibility: str = "private"
    max_participants: int = Field(gt=0)
    idle_timeout_seconds: int = Field(ge=0)
    media: RoomMediaConfig
    permissions: RoomPermissionConfig
    region: RoomRegionConfig

    model_config = ConfigDict(extra="forbid")


# =========================================================
# Session & Request-level Config
# =========================================================

class ReconnectConfig(BaseModel):
    enabled: bool = True
    grace_period_seconds: int = Field(ge=0)

    model_config = ConfigDict(extra="forbid")


class SessionConfig(BaseModel):
    device_type: str
    device_id: Optional[str] = None
    network_type: Optional[str] = None
    reconnect: ReconnectConfig
    token_ttl_seconds: int = Field(default=3600, gt=0)
    model_config = ConfigDict(extra="forbid")


class RequestOverrideConfig(BaseModel):
    video_quality: Optional[VideoQuality] = None
    region_hint: Optional[str] = None
    force_turn: Optional[bool] = None

    model_config = ConfigDict(extra="forbid")


# =========================================================
# Final Resolved SDK Config (output of resolver)
# =========================================================

class VideoSDKConfig(BaseModel):
    version: str
    global_config: GlobalConfig
    tenant_config: TenantConfig
    app_config: Optional[AppConfig] = None
    room_config: Optional[RoomConfig] = None
    session_config: Optional[SessionConfig] = None
    request_overrides: Optional[RequestOverrideConfig] = None

    model_config = ConfigDict(extra="forbid")

