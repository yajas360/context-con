"""Pydantic v2 models for Trail step-up playbooks and auditable reason rendering."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, model_validator

PlaybookAction = Literal["allow", "challenge", "block"]
TakeoverStage = Literal["benign", "recon", "takeover_in_progress", "draining_imminent"]


class PlaybookRule(BaseModel):
    """Single configurable playbook rule mapping trail metrics to an auditable action."""

    rule_id: str = Field(min_length=1, pattern=r"^PB-[A-Z0-9-]+$")
    name: str = Field(min_length=1)
    description: str = ""
    priority: int = Field(default=50, ge=0, le=1000)
    enabled: bool = True
    action: PlaybookAction
    min_trail_score: float = Field(default=0.0, ge=0.0, le=1.0)
    max_trail_score: float = Field(default=1.0, ge=0.0, le=1.0)
    min_channels: int = Field(default=0, ge=0, le=4)
    stages: list[TakeoverStage] = Field(min_length=1)
    requires_ring_link: bool = False
    requires_confirmed_pattern: bool = False
    reason_template: str = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_score_bounds(self) -> PlaybookRule:
        if self.min_trail_score > self.max_trail_score:
            raise ValueError(
                f"Rule {self.rule_id}: min_trail_score ({self.min_trail_score}) "
                f"cannot exceed max_trail_score ({self.max_trail_score})"
            )
        return self


class PlaybookConfig(BaseModel):
    """Top-level YAML configuration schema for Trail playbooks."""

    version: str = Field(default="1.0", min_length=1)
    rules: list[PlaybookRule] = Field(min_length=1)

    @model_validator(mode="after")
    def _validate_unique_rule_ids(self) -> PlaybookConfig:
        seen: set[str] = set()
        for rule in self.rules:
            if rule.rule_id in seen:
                raise ValueError(f"Duplicate playbook rule_id: {rule.rule_id}")
            seen.add(rule.rule_id)
        return self


class PlaybookRuleUpdate(BaseModel):
    """Partial update payload for tuning playbook rules via API or studio."""

    name: str | None = Field(default=None, min_length=1)
    description: str | None = None
    priority: int | None = Field(default=None, ge=0, le=1000)
    enabled: bool | None = None
    action: PlaybookAction | None = None
    min_trail_score: float | None = Field(default=None, ge=0.0, le=1.0)
    max_trail_score: float | None = Field(default=None, ge=0.0, le=1.0)
    min_channels: int | None = Field(default=None, ge=0, le=4)
    stages: list[TakeoverStage] | None = Field(default=None, min_length=1)
    requires_ring_link: bool | None = None
    requires_confirmed_pattern: bool | None = None
    reason_template: str | None = Field(default=None, min_length=1)


class PlaybookEvaluationContext(BaseModel):
    """Input facts used to evaluate playbook rules and render auditable reasons."""

    account_id: str = Field(min_length=1)
    trail_score: float = Field(ge=0.0, le=1.0)
    stage: TakeoverStage
    channel_count: int = Field(ge=0, le=4)
    ring_id: str | None = None
    matched_confirmed_patterns: list[str] = Field(default_factory=list)
    signal_types: list[str] = Field(default_factory=list)
    entities: dict[str, str] = Field(default_factory=dict)


class PlaybookMatchResult(BaseModel):
    """Deterministic outcome from matching a playbook rule."""

    rule_id: str
    rule_name: str
    action: PlaybookAction
    reason: str
