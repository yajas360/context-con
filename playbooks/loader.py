"""YAML loader, validator, rule updater, and reason renderer for Trail playbooks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from .models import (
    PlaybookAction,
    PlaybookConfig,
    PlaybookEvaluationContext,
    PlaybookMatchResult,
    PlaybookRule,
    PlaybookRuleUpdate,
)

DEFAULT_PLAYBOOK_PATH = Path(__file__).resolve().parent / "rules" / "ato_playbooks.yaml"


class _SafeDict(dict[str, Any]):
    """Fallback dictionary for string.format_map so missing keys stay explicit."""

    def __missing__(self, key: str) -> str:
        return f"<{key}:unknown>"


def _format_signal_summary(signal_types: list[str]) -> str:
    if not signal_types:
        return "no anomalous signals"
    unique = list(dict.fromkeys(signal_types))
    return " + ".join(unique)


def _format_entity_summary(entities: dict[str, str]) -> str:
    cleaned = [f"{k}={v}" for k, v in sorted(entities.items()) if v]
    return ", ".join(cleaned) if cleaned else "none"


def render_reason(rule: PlaybookRule, ctx: PlaybookEvaluationContext) -> str:
    """Render a deterministic, regulator-ready audit explanation for a matched rule."""
    matched_patterns = (
        ", ".join(ctx.matched_confirmed_patterns) if ctx.matched_confirmed_patterns else "none"
    )
    values = _SafeDict(
        rule_id=rule.rule_id,
        rule_name=rule.name,
        action=rule.action,
        account_id=ctx.account_id,
        trail_score=ctx.trail_score,
        stage=ctx.stage,
        channel_count=ctx.channel_count,
        ring_id=ctx.ring_id or "none",
        matched_patterns=matched_patterns,
        signal_summary=_format_signal_summary(ctx.signal_types),
        entity_summary=_format_entity_summary(ctx.entities),
    )
    rendered = " ".join(rule.reason_template.format_map(values).split())
    if not rendered:
        return (
            f"{rule.action.upper()}: Account {ctx.account_id} matched playbook {rule.rule_id} "
            f"(score={ctx.trail_score:.2f}, stage={ctx.stage})."
        )
    return rendered


def _rule_matches(rule: PlaybookRule, ctx: PlaybookEvaluationContext) -> bool:
    if not rule.enabled:
        return False
    if ctx.trail_score < rule.min_trail_score or ctx.trail_score > rule.max_trail_score:
        return False
    if ctx.channel_count < rule.min_channels:
        return False
    if ctx.stage not in rule.stages:
        return False
    if rule.requires_ring_link and not ctx.ring_id:
        return False
    return not (rule.requires_confirmed_pattern and not ctx.matched_confirmed_patterns)


def _fallback_decision(ctx: PlaybookEvaluationContext) -> PlaybookMatchResult:
    """Deterministic safety fallback if custom rules leave a gap."""
    action: PlaybookAction
    if ctx.trail_score >= 0.80 or ctx.stage == "draining_imminent":
        action = "block"
        rule_id = "PB-FALLBACK-BLOCK"
    elif ctx.trail_score >= 0.55 or ctx.stage == "takeover_in_progress" or ctx.ring_id:
        action = "challenge"
        rule_id = "PB-FALLBACK-CHALLENGE"
    else:
        action = "allow"
        rule_id = "PB-FALLBACK-ALLOW"

    reason = (
        f"{action.capitalize()}ed: Account {ctx.account_id} evaluated by {rule_id} "
        f"(score {ctx.trail_score:.2f}, stage '{ctx.stage}', "
        f"signals: {_format_signal_summary(ctx.signal_types)}, "
        f"entities: {_format_entity_summary(ctx.entities)})."
    )
    if action == "allow":
        reason = reason.replace("Alloweded:", "Allowed:")
    elif action == "block":
        reason = reason.replace("Blocked:", "Blocked:").replace("Blockeded:", "Blocked:")
    elif action == "challenge":
        reason = reason.replace("Challengeed:", "Challenged:")

    return PlaybookMatchResult(
        rule_id=rule_id,
        rule_name="Fallback Threshold Policy",
        action=action,
        reason=reason,
    )


class PlaybookRegistry:
    """In-memory registry of validated YAML playbook rules with live update support."""

    def __init__(self, config: PlaybookConfig) -> None:
        self._config = config

    @classmethod
    def from_yaml(cls, path: Path | str = DEFAULT_PLAYBOOK_PATH) -> PlaybookRegistry:
        """Load and validate playbooks from a YAML file."""
        yaml_path = Path(path)
        raw_text = yaml_path.read_text(encoding="utf-8")
        data = yaml.safe_load(raw_text)
        config = PlaybookConfig.model_validate(data)
        return cls(config)

    @property
    def version(self) -> str:
        return self._config.version

    def list_rules(self, *, enabled_only: bool = False) -> list[PlaybookRule]:
        """Return playbook rules ordered by descending priority, then rule_id."""
        rules = [r for r in self._config.rules if not enabled_only or r.enabled]
        return sorted(rules, key=lambda r: (-r.priority, r.rule_id))

    def get_rule(self, rule_id: str) -> PlaybookRule:
        """Return a single playbook rule by ID or raise KeyError."""
        for rule in self._config.rules:
            if rule.rule_id == rule_id:
                return rule
        raise KeyError(f"Unknown playbook rule_id: {rule_id}")

    def update_rule(self, rule_id: str, update: PlaybookRuleUpdate | dict[str, Any]) -> PlaybookRule:
        """Validate and apply a partial update to an existing rule."""
        patch = (
            update
            if isinstance(update, PlaybookRuleUpdate)
            else PlaybookRuleUpdate.model_validate(update)
        )
        patch_data = patch.model_dump(exclude_none=True)

        updated_rules: list[PlaybookRule] = []
        updated_target: PlaybookRule | None = None
        for rule in self._config.rules:
            if rule.rule_id == rule_id:
                merged = rule.model_dump()
                merged.update(patch_data)
                updated_target = PlaybookRule.model_validate(merged)
                updated_rules.append(updated_target)
            else:
                updated_rules.append(rule)

        if updated_target is None:
            raise KeyError(f"Unknown playbook rule_id: {rule_id}")

        self._config = PlaybookConfig(version=self._config.version, rules=updated_rules)
        return updated_target

    def evaluate(self, ctx: PlaybookEvaluationContext) -> PlaybookMatchResult:
        """Evaluate rules in priority order and return the first match with audit reason."""
        for rule in self.list_rules(enabled_only=True):
            if _rule_matches(rule, ctx):
                return PlaybookMatchResult(
                    rule_id=rule.rule_id,
                    rule_name=rule.name,
                    action=rule.action,
                    reason=render_reason(rule, ctx),
                )
        return _fallback_decision(ctx)


def load_playbooks(path: Path | str = DEFAULT_PLAYBOOK_PATH) -> PlaybookRegistry:
    """Convenience loader returning a validated PlaybookRegistry."""
    return PlaybookRegistry.from_yaml(path)
