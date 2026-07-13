"""Identifier helpers for random entities and deterministic artifacts."""

from hashlib import sha256
from uuid import uuid4


def new_id(prefix: str) -> str:
    """Create a prefixed random identifier."""

    return f"{prefix}_{uuid4().hex}"


def stable_id(prefix: str, *parts: str) -> str:
    """Create a prefixed deterministic identifier from ordered string parts."""

    digest = sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:24]
    return f"{prefix}_{digest}"
