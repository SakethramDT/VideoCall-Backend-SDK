import logging
import sys
from logging.handlers import RotatingFileHandler
from datetime import datetime, timedelta, timezone

import structlog
from app.core.settings import settings


LOG_FILE = "logs/video-backend-sdk.log"

# ----------------------------
# IST timezone (safe fallback)
# ----------------------------
try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    # Fallback: IST = UTC + 5:30 (works everywhere)
    IST = timezone(timedelta(hours=5, minutes=30))


def ist_timestamp(_, __, event_dict):
    """
    Add IST timestamp to event_dict
    Format: YYYY-MM-DD HH:MM:SS
    """
    event_dict["timestamp"] = datetime.now(IST).strftime("%Y-%m-%d %H:%M:%S")
    return event_dict


def custom_renderer(_, __, event_dict):
    """
    Custom renderer for plain text logs.

    Output format:
    2026-02-03 11:29:06 INFO MediaSDK started key=value
    """
    ts = event_dict.pop("timestamp", "")
    lvl = event_dict.pop("level", "").upper()
    event = event_dict.pop("event", "")

    rest = " ".join(f"{k}={v}" for k, v in event_dict.items())
    return f"{ts} {lvl} {event} {rest}".strip()


def setup_logging() -> None:
    """
    Configure structured logging for the entire application.
    Call this ONCE at app startup.
    """

    logging.basicConfig(
        level=logging.INFO,
        format="%(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            RotatingFileHandler(
                LOG_FILE,
                maxBytes=10 * 1024 * 1024,  # 10 MB
                backupCount=5,
            ),
        ],
    )

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,

            # ✅ IST timestamp (safe)
            ist_timestamp,

            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,

            custom_renderer,
        ],
        wrapper_class=structlog.make_filtering_bound_logger(logging.INFO),
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )
