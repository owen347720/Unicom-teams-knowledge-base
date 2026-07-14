"""Recursive sensitive-value redaction."""

from collections.abc import Mapping

_SENSITIVE_KEYS = {"api_key", "authorization", "password", "secret", "token"}


def redact(value: object) -> object:
    if isinstance(value, Mapping):
        return {
            str(key): "[REDACTED]" if str(key).lower() in _SENSITIVE_KEYS else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    return value
