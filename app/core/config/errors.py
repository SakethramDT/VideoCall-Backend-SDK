# app/core/config/errors.py

class ConfigError(Exception):
    pass


class ConfigOverrideNotAllowed(ConfigError):
    pass


class ConfigLimitExceeded(ConfigError):
    pass
