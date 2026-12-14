"""Unit tests verifying StepUpAgent playbook evaluation and 100% explainability."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from agents.step_up import CorrelatorAssessmentInput, StepUpAgent, StepUpDecisionRecord
from pydantic import BaseModel, Field


class _Entities(BaseModel):
    ip: str | None = None
    asn: str | None = None
    device_fingerprint: str | None = None
    payee_id: str | None = None
    contact_hash: str | None = None


class _Signal(BaseModel):
    signal_id: str
    account_id: str
    channel: str
    signal_type: str
    severity: float
    entities: _Entities = Field(default_factory=_Entities)
    timestamp: datetime
    ttl_seconds: int = 86400


class _MemoryDouble:
    def __init__(self) -> None:
        self.signals: list[_Signal] = []
        self.written_decisions: list[StepUpDecisionRecord] = []

    def query_raw_signals(
        self,
        account_id: str | None = None,
        channel: Any = None,
        now: datetime | None = None,
    ) -> list[_Signal]:
        current = now or datetime.now(UTC)
        return [
            s
            for s in self.signals
            if (account_id is None or s.account_id == account_id)
            and (channel is None or s.channel == channel)
            and (s.timestamp + timedelta(seconds=s.ttl_seconds) > current)
        ]

    def write_step_up_decision(self, decision: StepUpDecisionRecord) -> StepUpDecisionRecord:
        self.written_decisions.append(decision)
        return decision


def test_multi_channel_draining_imminent_blocks_with_playbook_citation() -> None:
    store = _MemoryDouble()
    now = datetime(2026, 12, 8, 12, 20, tzinfo=UTC)
    store.signals.extend(
        [
            _Signal(
                signal_id="sig_1",
                account_id="acct_1042",
                channel="login",
                signal_type="credential_burst",
                severity=0.60,
                entities=_Entities(ip="185.220.101.4", asn="AS205100"),
                timestamp=now - timedelta(minutes=15),
            ),
            _Signal(
                signal_id="sig_2",
                account_id="acct_1042",
                channel="device",
                signal_type="new_device_fingerprint",
                severity=0.55,
                entities=_Entities(device_fingerprint="fp_9a8b7c"),
                timestamp=now - timedelta(minutes=10),
            ),
            _Signal(
                signal_id="sig_3",
                account_id="acct_1042",
                channel="support_reset",
                signal_type="password_reset",
                severity=0.70,
                entities=_Entities(contact_hash="sha256:abc"),
                timestamp=now - timedelta(minutes=5),
            ),
            _Signal(
                signal_id="sig_4",
                account_id="acct_1042",
                channel="transaction",
                signal_type="small_test_payment",
                severity=0.75,
                entities=_Entities(payee_id="payee_889"),
                timestamp=now - timedelta(minutes=1),
            ),
        ]
    )

    agent = StepUpAgent(store)
    assessment = CorrelatorAssessmentInput(
        assessment_id="asmt_001",
        account_id="acct_1042",
        trail_score=0.89,
        stage="draining_imminent",
        contributing_signals=["sig_1", "sig_2", "sig_3", "sig_4"],
        timestamp=now,
    )
    decision = agent.evaluate(assessment, now=now)

    assert decision.decision == "block"
    assert decision.playbook_rule_id == "PB-ATO-004"
    assert "PB-ATO-004" in decision.reason
    assert "payee_889" in decision.reason
    assert len(store.written_decisions) == 1
    assert len(agent.get_decisions("acct_1042")) == 1


def test_ring_linked_neighbor_gets_challenged_with_ring_reason() -> None:
    store = _MemoryDouble()
    now = datetime(2026, 12, 8, 13, 15, tzinfo=UTC)
    store.signals.append(
        _Signal(
            signal_id="sig_ring_1",
            account_id="acct_ring_02",
            channel="device",
            signal_type="device_reuse_across_accounts",
            severity=0.50,
            entities=_Entities(device_fingerprint="fp_ring_mule_01"),
            timestamp=now - timedelta(minutes=3),
        )
    )

    agent = StepUpAgent(store)
    decision = agent.evaluate(
        CorrelatorAssessmentInput(
            account_id="acct_ring_02",
            trail_score=0.52,
            stage="recon",
            contributing_signals=["sig_ring_1"],
            ring_id="ring_04",
            timestamp=now,
        ),
        now=now,
    )

    assert decision.decision == "challenge"
    assert decision.playbook_rule_id == "PB-ATO-003"
    assert "ring_04" in decision.reason
    assert "PB-ATO-003" in decision.reason


def test_all_decisions_are_100_percent_explainable() -> None:
    store = _MemoryDouble()
    now = datetime(2026, 12, 8, 14, 0, tzinfo=UTC)
    agent = StepUpAgent(store)

    scenarios = [
        CorrelatorAssessmentInput(account_id="acct_a", trail_score=0.10, stage="benign"),
        CorrelatorAssessmentInput(account_id="acct_b", trail_score=0.40, stage="recon"),
        CorrelatorAssessmentInput(
            account_id="acct_c",
            trail_score=0.65,
            stage="takeover_in_progress",
            ring_id="ring_01",
        ),
        CorrelatorAssessmentInput(
            account_id="acct_d",
            trail_score=0.92,
            stage="draining_imminent",
            matched_confirmed_patterns=["pat_01"],
        ),
    ]

    for item in scenarios:
        res = agent.evaluate(item, now=now)
        assert res.playbook_rule_id.startswith("PB-")
        assert res.reason.strip() != ""
        assert res.playbook_rule_id in res.reason
