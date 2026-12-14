"""Pydantic v2 contracts and shared-memory protocol for the Support & Reset Agent."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, Protocol, runtime_checkable
from uuid import uuid4

from pydantic import BaseModel, Field

ChannelType = Literal["login", "device", "support_reset", "transaction"]


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(UTC)


class SignalEntities(BaseModel):
    """Normalized entity identifiers extracted from a channel event."""

    ip: str | None = None
    asn: str | None = None
    device_fingerprint: str | None = None
    payee_id: str | None = None
    contact_hash: str | None = None


class ChannelEvent(BaseModel):
    """Incoming telemetry event normalized across Trail's four detection channels."""

    event_id: str = Field(default_factory=lambda: f"evt_{uuid4().hex[:12]}")
    account_id: str = Field(min_length=1)
    channel: ChannelType
    event_type: str = Field(min_length=1)
    timestamp: datetime = Field(default_factory=utc_now)
    ip: str | None = None
    asn: str | None = None
    device_fingerprint: str | None = None
    payee_id: str | None = None
    contact_value: str | None = None
    contact_hash: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class RiskSignal(BaseModel):
    """Short-retention risk signal stored in the raw_signals datapack."""

    signal_id: str = Field(default_factory=lambda: f"sig_{uuid4().hex[:12]}")
    account_id: str = Field(min_length=1)
    channel: ChannelType
    signal_type: str = Field(min_length=1)
    severity: float = Field(ge=0.0, le=1.0)
    entities: SignalEntities = Field(default_factory=SignalEntities)
    evidence: dict[str, Any] = Field(default_factory=dict)
    timestamp: datetime = Field(default_factory=utc_now)
    ttl_seconds: int = Field(default=86400, gt=0)


@runtime_checkable
class SharedMemoryProtocol(Protocol):
    """Structural interface matching memory.SharedMemoryStore."""

    def write_raw_signal(self, signal: Any) -> Any:
        """Persist a short-retention RiskSignal/RawSignal into raw_signals."""

    def query_raw_signals(
        self,
        account_id: str | None = None,
        channel: ChannelType | None = None,
        now: datetime | None = None,
    ) -> list[Any]:
        """Return active raw signals for an account and optional channel."""
