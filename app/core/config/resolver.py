# app/core/config/resolver.py

"""
Config Resolver

This module is responsible for:
- Combining multiple configuration layers
- Enforcing limits and override rules
- Producing a single, final SDK configuration object

IMPORTANT:
- No database access
- No FastAPI dependencies
- No business logic
"""

from copy import deepcopy
from typing import Optional

import structlog

from app.core.config.models import (
    VideoSDKConfig,
    GlobalConfig,
    TenantConfig,
    AppConfig,
    RoomConfig,
    SessionConfig,
    RequestOverrideConfig,
)

from app.core.config.errors import (
    ConfigLimitExceeded,
    ConfigOverrideNotAllowed,
)

logger = structlog.get_logger(__name__)


# =========================================================
# Helper: Deep merge dictionaries safely
# =========================================================

def deep_merge(base: dict, override: dict) -> dict:
    """
    Recursively merge two dictionaries.

    Rules:
    - Values from `override` take precedence
    - None values NEVER override existing values
    - Nested dicts are merged recursively
    """
    logger.debug("deep_merge.start")

    result = deepcopy(base)

    for key, value in override.items():
        if value is None:
            continue

        if (
            key in result
            and isinstance(result[key], dict)
            and isinstance(value, dict)
        ):
            result[key] = deep_merge(result[key], value)
        else:
            result[key] = value

    logger.debug("deep_merge.complete")
    return result


# =========================================================
# Enforcement helpers (rules, not validation)
# =========================================================

def enforce_room_limits(
    tenant_config: TenantConfig,
    room_config: RoomConfig,
) -> None:
    """
    Ensure room configuration does not exceed tenant limits.
    """

    logger.debug(
        "enforce_room_limits.check",
        room_max_participants=room_config.max_participants,
        tenant_max_participants=tenant_config.limits.max_participants_per_room,
    )

    if room_config.max_participants > tenant_config.limits.max_participants_per_room:
        logger.warning(
            "enforce_room_limits.exceeded",
            room_max_participants=room_config.max_participants,
            tenant_max_participants=tenant_config.limits.max_participants_per_room,
        )
        raise ConfigLimitExceeded(
            f"Room max_participants ({room_config.max_participants}) "
            f"exceeds tenant limit ({tenant_config.limits.max_participants_per_room})"
        )

    logger.debug("enforce_room_limits.ok")


def enforce_request_overrides(
    room_config: RoomConfig,
    overrides: RequestOverrideConfig,
) -> None:
    """
    Ensure request-level overrides do not bypass room rules.
    """

    logger.debug(
        "enforce_request_overrides.check",
        has_video_override=overrides.video_quality is not None,
        video_enabled=room_config.media.video,
    )

    # Example rule: cannot touch video quality if video is disabled
    if overrides.video_quality is not None:
        if not room_config.media.video:
            logger.warning(
                "enforce_request_overrides.not_allowed",
                reason="video_disabled",
            )
            raise ConfigOverrideNotAllowed(
                "Cannot override video quality when video is disabled in room config"
            )

    logger.debug("enforce_request_overrides.ok")


# =========================================================
# Config Resolver (main entry point)
# =========================================================

class ConfigResolver:
    """
    Resolves all config layers into a single final SDK config.

    This object is meant to be:
    - Created per request / per connection
    - Used by APIs, WebSockets, and services
    """

    def __init__(
        self,
        *,
        global_config: GlobalConfig,
        tenant_config: TenantConfig,
        app_config: Optional[AppConfig] = None,
    ):
        self.global_config = global_config
        self.tenant_config = tenant_config
        self.app_config = app_config

        logger.debug(
            "ConfigResolver.initialized",
            has_app_config=app_config is not None,
        )

    # -----------------------------------------------------

    def resolve_room_config(
        self,
        room_config: Optional[RoomConfig],
    ) -> Optional[RoomConfig]:
        """
        Validate and freeze room-level configuration.
        """

        if room_config is None:
            logger.debug("resolve_room_config.skip")
            return None

        logger.debug("resolve_room_config.start")
        enforce_room_limits(self.tenant_config, room_config)
        logger.debug("resolve_room_config.complete")

        return room_config

    # -----------------------------------------------------

    def resolve_request_overrides(
        self,
        room_config: Optional[RoomConfig],
        overrides: Optional[RequestOverrideConfig],
    ) -> Optional[RequestOverrideConfig]:
        """
        Validate request-level overrides.
        These are ephemeral and never persisted.
        """

        if overrides is None or room_config is None:
            logger.debug(
                "resolve_request_overrides.skip",
                has_room_config=room_config is not None,
                has_overrides=overrides is not None,
            )
            return None

        logger.debug("resolve_request_overrides.start")
        enforce_request_overrides(room_config, overrides)
        logger.debug("resolve_request_overrides.complete")

        return overrides

    # -----------------------------------------------------

    def resolve(
        self,
        *,
        room_config: Optional[RoomConfig],
        session_config: Optional[SessionConfig],
        request_overrides: Optional[RequestOverrideConfig],
    ) -> VideoSDKConfig:
        """
        Resolve and return the final SDK configuration
        for this request lifecycle.
        """

        logger.info(
            "config_resolution.start",
            has_room_config=room_config is not None,
            has_session_config=session_config is not None,
            has_request_overrides=request_overrides is not None,
        )

        resolved_room = self.resolve_room_config(room_config)
        resolved_overrides = self.resolve_request_overrides(
            resolved_room,
            request_overrides,
        )

        final_config = VideoSDKConfig(
            version="1.0.0",
            global_config=self.global_config,
            tenant_config=self.tenant_config,
            app_config=self.app_config,
            room_config=resolved_room,
            session_config=session_config,
            request_overrides=resolved_overrides,
        )

        logger.info("config_resolution.complete")

        return final_config
