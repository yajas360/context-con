"""Unit tests for the Trail Attack-Trail Simulator fixtures and runner."""

from __future__ import annotations

import pytest
from simulator import ChannelEvent, ScenarioRunner


def test_all_required_scenarios_discoverable_and_valid() -> None:
    runner = ScenarioRunner()
    scenarios = runner.list_scenarios()
    assert {"ato_classic", "benign_traveler", "fraud_ring_cluster"} <= set(scenarios)

    for scenario_id in ("ato_classic", "benign_traveler", "fraud_ring_cluster"):
        definition = runner.load_scenario(scenario_id)
        assert definition.scenario_id == scenario_id
        assert len(definition.events) >= 3
        for event in definition.events:
            assert isinstance(event, ChannelEvent)


def test_instant_replay_is_deterministic() -> None:
    runner = ScenarioRunner()
    seen_ids: list[str] = []

    results_a = runner.run_instant("ato_classic", handler=lambda e: seen_ids.append(e.event_id) or e.channel)
    results_b = runner.run_instant("ato_classic")

    assert len(results_a) == 5
    assert [r.event.event_id for r in results_a] == [r.event.event_id for r in results_b]
    assert [r.event.channel for r in results_a] == [
        "login",
        "device",
        "support_reset",
        "transaction",
        "transaction",
    ]
    assert len(seen_ids) == 5


def test_step_by_step_playback_and_reset() -> None:
    runner = ScenarioRunner()
    session = runner.start_session("benign_traveler", handler=lambda e: f"processed:{e.event_type}")

    assert session.total_steps == 3
    assert session.remaining() == 3
    assert not session.is_complete

    first = session.step_next()
    assert first is not None
    assert first.step_index == 0
    assert first.handler_output == "processed:ip_asn_change"
    assert session.remaining() == 2

    rest = session.run_remaining()
    assert len(rest) == 2
    assert session.is_complete
    assert session.step_next() is None

    session.reset()
    assert session.cursor == 0
    assert session.remaining() == 3
    assert session.results == []


def test_fraud_ring_cluster_links_multiple_accounts_and_shared_entities() -> None:
    runner = ScenarioRunner()
    ring = runner.load_scenario("fraud_ring_cluster")

    accounts = {e.account_id for e in ring.events}
    fingerprints = {e.device_fingerprint for e in ring.events if e.device_fingerprint}
    payees = {e.payee_id for e in ring.events if e.payee_id}

    assert len(accounts) == 4
    assert "fp_ring_mule_01" in fingerprints
    assert "payee_mule_889" in payees


def test_unknown_scenario_raises_key_error() -> None:
    runner = ScenarioRunner()
    with pytest.raises(KeyError):
        runner.load_scenario("does_not_exist")
