"""Pydantic v2 schemas for Trail attack-trail simulator fixtures and runner output."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, Field

ChannelType = Literal["login", "device", "support_reset", "transaction"]


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(UTC)


class ChannelEvent(BaseModel):
    """Normalized channel telemetry event consumed by Trail's detection agents."""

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


class ScenarioDefinition(BaseModel):
    """Validated attack or control scenario loaded from YAML fixtures."""

    scenario_id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    description: str = ""
    expected_outcome: Literal["allow", "challenge", "block"]
    events: list[ChannelEvent] = Field(min_length=1)


class StepExecutionResult(BaseModel):
    """Result recorded for a single replayed simulator event."""

    step_index: int = Field(ge=0)
    total_steps: int = Field(ge=1)
    scenario_id: str
    event: ChannelEvent
    handler_output: Any = None
