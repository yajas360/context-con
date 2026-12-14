"""Unit tests for the Trail Support & Reset Detection Agent."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from agents.support_reset import (
    ChannelEvent,
    RiskSignal,
    SignalEntities,
    SupportResetAgent,
    normalize_contact_hash,
)


class InMemoryTestStore:
    """Minimal SharedMemoryStore test double matching memory.SharedMemoryStore."""

    def __init__(self) -> None:
        self.signals: list[RiskSignal] = []
        self.confirmed: list[dict[str, Any]] = []

    def write_raw_signal(self, signal: RiskSignal) -> RiskSignal:
        self.signals.append(signal)
        return signal

    def query_raw_signals(
        self,
        account_id: str | None = None,
        channel: str | None = None,
        now: datetime | None = None,
    ) -> list[RiskSignal]:
        current = now or datetime.now(UTC)
        results = []
        for sig in self.signals:
            if sig.timestamp + timedelta(seconds=sig.ttl_seconds) <= current:
                continue
            if account_id is not None and sig.account_id != account_id:
                continue
            if channel is not None and sig.channel != channel:
                continue
            results.append(sig)
        return results

    def match_confirmed_patterns(
        self,
        device_fingerprints: list[str] | None = None,
        ips: list[str] | None = None,
    ) -> list[dict[str, Any]]:
        fp_set = set(device_fingerprints or [])
        ip_set = set(ips or [])
        return [
            pat
            for pat in self.confirmed
            if fp_set.intersection(pat.get("device_fingerprints", []))
            or ip_set.intersection(pat.get("ips", []))
        ]


def test_benign_verified_password_reset_emits_none() -> None:
    store = InMemoryTestStore()
    agent = SupportResetAgent(store)

    evt = ChannelEvent(
        account_id="acct_benign",
        channel="support_reset",
        event_type="password_reset",
        ip="203.0.113.10",
        device_fingerprint="fp_known_laptop",
        metadata={"known_device": True, "mfa_verified": True},
    )
    assert agent.process(evt) is None
    assert store.signals == []


def test_unwatched_or_other_channel_event_emits_none() -> None:
    store = InMemoryTestStore()
    agent = SupportResetAgent(store)

    assert (
        agent.process(
            ChannelEvent(
                account_id="acct_1",
                channel="support_reset",
                event_type="help_center_view",
            )
        )
        is None
    )
    assert (
        agent.process(
            ChannelEvent(
                account_id="acct_1",
                channel="login",
                event_type="password_reset",
            )
        )
        is None
    )


def test_reset_following_login_and_device_signals_elevates_severity() -> None:
    store = InMemoryTestStore()
    base_ts = datetime(2026, 12, 8, 12, 0, tzinfo=UTC)

    store.write_raw_signal(
        RiskSignal(
            signal_id="sig_login_1",
            account_id="acct_1042",
            channel="login",
            signal_type="credential_burst",
            severity=0.60,
            entities=SignalEntities(ip="185.220.101.4", asn="AS205100"),
            timestamp=base_ts,
        )
    )
    store.write_raw_signal(
        RiskSignal(
            signal_id="sig_device_1",
            account_id="acct_1042",
            channel="device",
            signal_type="device_reuse_across_accounts",
            severity=0.65,
            entities=SignalEntities(device_fingerprint="fp_9a8b7c"),
            timestamp=base_ts + timedelta(minutes=2),
        )
    )

    agent = SupportResetAgent(store)
    reset_evt = ChannelEvent(
        account_id="acct_1042",
        channel="support_reset",
        event_type="password_reset",
        ip="185.220.101.4",
        device_fingerprint="fp_9a8b7c",
        contact_value="attacker-backup@example.com",
        timestamp=base_ts + timedelta(minutes=5),
    )
    signal = agent.process(reset_evt)

    assert signal is not None
    assert signal.signal_type == "password_reset"
    assert signal.severity >= 0.70
    assert signal.entities.contact_hash is not None
    assert signal.entities.contact_hash.startswith("sha256:")
    assert signal.evidence["prior_login_signal_ids"] == ["sig_login_1"]
    assert signal.evidence["prior_device_signal_ids"] == ["sig_device_1"]
    assert signal.evidence["elevated_by_cross_channel_context"] is True


def test_contact_detail_change_hashes_contact_and_records_chain() -> None:
    store = InMemoryTestStore()
    store.confirmed.append({"pattern_id": "pat_known_01", "ips": ["185.220.101.4"]})
    agent = SupportResetAgent(store)

    evt = ChannelEvent(
        account_id="acct_1042",
        channel="support_reset",
        event_type="contact_detail_change",
        ip="185.220.101.4",
        contact_value="+15550199",
        metadata={"change_field": "phone"},
    )
    signal = agent.process(evt)

    assert signal is not None
    assert signal.signal_type == "contact_detail_change"
    assert signal.severity >= 0.70
    assert signal.entities.contact_hash == normalize_contact_hash(contact_value="+15550199")
    assert signal.evidence["matched_confirmed_patterns"] == ["pat_known_01"]
    assert signal.evidence["change_field"] == "phone"
