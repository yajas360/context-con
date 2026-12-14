"""Unit tests for Trail playbooks YAML rules, validation, updates, and reasons."""

from __future__ import annotations

from pathlib import Path

import pytest
from playbooks import (
    PlaybookConfig,
    PlaybookEvaluationContext,
    PlaybookRegistry,
    PlaybookRule,
    PlaybookRuleUpdate,
    load_playbooks,
)
from pydantic import ValidationError


def test_default_playbooks_load_and_validate() -> None:
    registry = load_playbooks()
    rules = registry.list_rules()
    rule_ids = {rule.rule_id for rule in rules}
    assert {"PB-ATO-001", "PB-ATO-002", "PB-ATO-003", "PB-ATO-004", "PB-ATO-005"} <= rule_ids
    assert rules[0].priority >= rules[-1].priority


def test_confirmed_pattern_blocks_with_auditable_reason() -> None:
    registry = load_playbooks()
    ctx = PlaybookEvaluationContext(
        account_id="acct_1042",
        trail_score=0.76,
        stage="takeover_in_progress",
        channel_count=3,
        matched_confirmed_patterns=["pat_known_mule_01"],
        signal_types=["credential_burst", "new_device_fingerprint", "password_reset"],
        entities={"ip": "185.220.101.4", "device_fingerprint": "fp_9a8b7c"},
    )
    result = registry.evaluate(ctx)
    assert result.rule_id == "PB-ATO-005"
    assert result.action == "block"
    assert "PB-ATO-005" in result.reason
    assert "pat_known_mule_01" in result.reason
    assert "fp_9a8b7c" in result.reason


def test_draining_imminent_multi_channel_blocks() -> None:
    registry = load_playbooks()
    ctx = PlaybookEvaluationContext(
        account_id="acct_1042",
        trail_score=0.89,
        stage="draining_imminent",
        channel_count=4,
        signal_types=[
            "credential_burst",
            "device_reuse_across_accounts",
            "password_reset",
            "small_test_payment",
        ],
        entities={"ip": "185.220.101.4", "payee_id": "payee_889"},
    )
    result = registry.evaluate(ctx)
    assert result.rule_id == "PB-ATO-004"
    assert result.action == "block"
    assert "PB-ATO-004" in result.reason
    assert "small_test_payment" in result.reason
    assert "payee_889" in result.reason


def test_fraud_ring_link_triggers_challenge() -> None:
    registry = load_playbooks()
    ctx = PlaybookEvaluationContext(
        account_id="acct_1089",
        trail_score=0.52,
        stage="recon",
        channel_count=1,
        ring_id="ring_04",
        signal_types=["device_reuse_across_accounts"],
        entities={"device_fingerprint": "fp_9a8b7c"},
    )
    result = registry.evaluate(ctx)
    assert result.rule_id == "PB-ATO-003"
    assert result.action == "challenge"
    assert "ring_04" in result.reason
    assert "PB-ATO-003" in result.reason


def test_benign_activity_allows_with_reason() -> None:
    registry = load_playbooks()
    ctx = PlaybookEvaluationContext(
        account_id="acct_2001",
        trail_score=0.22,
        stage="recon",
        channel_count=1,
        signal_types=["ip_asn_change"],
        entities={"ip": "203.0.113.10"},
    )
    result = registry.evaluate(ctx)
    assert result.rule_id == "PB-ATO-001"
    assert result.action == "allow"
    assert "PB-ATO-001" in result.reason


def test_update_rule_changes_evaluation_outcome() -> None:
    registry = load_playbooks()
    updated = registry.update_rule(
        "PB-ATO-002",
        PlaybookRuleUpdate(action="block", min_trail_score=0.50),
    )
    assert updated.action == "block"
    ctx = PlaybookEvaluationContext(
        account_id="acct_3001",
        trail_score=0.58,
        stage="takeover_in_progress",
        channel_count=2,
        signal_types=["credential_burst", "password_reset"],
    )
    result = registry.evaluate(ctx)
    assert result.rule_id == "PB-ATO-002"
    assert result.action == "block"


def test_invalid_bounds_and_duplicate_rule_ids_fail_validation(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        PlaybookRule(
            rule_id="PB-ATO-999",
            name="Invalid bounds",
            action="challenge",
            min_trail_score=0.9,
            max_trail_score=0.4,
            stages=["recon"],
            reason_template="Test {rule_id}",
        )

    bad_yaml = tmp_path / "dup.yaml"
    bad_yaml.write_text(
        """
version: "1.0"
rules:
  - rule_id: "PB-ATO-001"
    name: "First"
    action: "allow"
    stages: ["benign"]
    reason_template: "Ok {rule_id}"
  - rule_id: "PB-ATO-001"
    name: "Duplicate"
    action: "block"
    stages: ["draining_imminent"]
    reason_template: "Block {rule_id}"
""",
        encoding="utf-8",
    )
    with pytest.raises((ValidationError, ValueError)):
        PlaybookRegistry.from_yaml(bad_yaml)

    assert PlaybookConfig.model_fields["rules"] is not None
