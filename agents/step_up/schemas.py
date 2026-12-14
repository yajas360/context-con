"""Pydantic v2 contracts for the Trail Step-Up Decision Agent."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Literal, Protocol, runtime_checkable
from uuid import uuid4

from pydantic import BaseModel, Field

TakeoverStage = Literal["benign", "recon", "takeover_in_progress", "draining_imminent"]
DecisionAction = Literal["allow", "challenge", "block"]


def utc_now() -> datetime:
    """Return timezone-aware current UTC timestamp."""
    return datetime.now(UTC)


class CorrelatorAssessmentInput(BaseModel):
    """Assessment snapshot produced by correlator/ and consumed by StepUpAgent."""

    assessment_id: str = Field(default_factory=lambda: f"asmt_{uuid4().hex[:12]}")
    account_id: str = Field(min_length=1)
    trail_score: float = Field(ge=0.0, le=1.0)
    stage: TakeoverStage
    contributing_signals: list[str] = Field(default_factory=list)
    matched_confirmed_patterns: list[str] = Field(default_factory=list)
    ring_id: str | None = None
    timestamp: datetime = Field(default_factory=utc_now)


class StepUpDecisionRecord(BaseModel):
    """Auditable Step-Up decision trace written to shared memory and decision history."""

    decision_id: str = Field(default_factory=lambda: f"dec_{uuid4().hex[:12]}")
    assessment_id: str = Field(min_length=1)
    account_id: str = Field(min_length=1)
    trail_score: float = Field(ge=0.0, le=1.0)
    stage: TakeoverStage
    decision: DecisionAction
    playbook_rule_id: str = Field(min_length=1)
    reason: str = Field(min_length=1)
    contributing_signals: list[str] = Field(default_factory=list)
    matched_confirmed_patterns: list[str] = Field(default_factory=list)
    ring_id: str | None = None
    timestamp: datetime = Field(default_factory=utc_now)


@runtime_checkable
class StepUpMemoryProtocol(Protocol):
    """Minimal shared-memory interface required by StepUpAgent."""

    def query_raw_signals(
        self,
        account_id: str | None = None,
        channel: Any = None,
        now: datetime | None = None,
    ) -> list[Any]:
        """Return active raw signals for an account."""
