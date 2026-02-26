# test_resolver_logging.py
from app.core.logging import setup_logging
from app.core.config.resolver import ConfigResolver

setup_logging()

resolver = ConfigResolver(
    global_config=...,
    tenant_config=...,
)

# This will emit INFO logs
resolver.resolve(
    room_config=None,
    session_config=None,
    request_overrides=None,
)
