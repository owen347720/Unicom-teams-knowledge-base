"""Stable errors shared across application boundaries."""

from collections.abc import Mapping
from types import MappingProxyType


class DomainError(Exception):
    """An expected domain failure safe to map at an interface boundary."""

    def __init__(
        self,
        *,
        code: str,
        safe_message: str,
        details: Mapping[str, object] | None = None,
    ) -> None:
        super().__init__(safe_message)
        self.code = code
        self.safe_message = safe_message
        self.details = MappingProxyType(dict(details or {}))
