"""Step-Up Decision Agent evaluating Correlator assessments against Playbooks."""

from __future__ import annotations

from contextlib import suppress
from datetime import UTC, datetime
from typing import Any

from playbooks import PlaybookEvaluationContext, PlaybookRegistry, load_playbooks

from .schemas import (
    CorrelatorAssessmentInput,
    StepUpDecisionRecord,
    StepUpMemoryProtocol,
)


def _attr(obj: Any, name: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(name, default)
    return getattr(obj, name, default)


def _extract_entities(signals: list[Any]) -> dict[str, str]:
    """Collect the most recent non-null entity values across contributing signals."""
    collected: dict[str, str] = {}
    for sig in signals:
        entities = _attr(sig, "entities", None)
        if entities is None:
            continue
        for key in ("ip", "asn", "device_fingerprint", "payee_id", "contact_hash"):
            val = _attr(entities, key, None)
            if val:
                collected[key] = str(val)
    return collected


class StepUpAgent:
    """Evaluates Correlator assessments with playbooks/ and writes auditable decisions."""

    def __init__(
        self,
        store: StepUpMemoryProtocol,
        registry: PlaybookRegistry | None = None,
    ) -> None:
        self._store = store
        self._registry = registry or load_playbooks()
        self._decisions: dict[str, list[StepUpDecisionRecord]] = {}

    @property
    def registry(self) -> PlaybookRegistry:
        return self._registry

    def _persist_decision(
        self,
        decision: StepUpDecisionRecord,
        assessment: Any,
    ) -> None:
        """Persist decision to shared memory if supported and keep local trace history."""
        self._decisions.setdefault(decision.account_id, []).append(decision)

        for method_name in ("write_step_up_decision", "write_decision", "record_decision"):
            writer = getattr(self._store, method_name, None)
            if callable(writer):
                writer(decision)
                break

        # Also enrich mutable/Pydantic CorrelatorAssessment objects when supported.
        if hasattr(assessment, "decision") and not isinstance(assessment, dict):
            with suppress(AttributeError, TypeError, ValueError):
                assessment.decision = decision.decision
                assessment.playbook_rule_id = decision.playbook_rule_id
                assessment.reason = decision.reason

    def get_decisions(self, account_id: str | None = None) -> list[StepUpDecisionRecord]:
        """Return recorded Step-Up decisions for an account or across all accounts."""
        if account_id is not None:
            return list(self._decisions.get(account_id, []))
        all_records: list[StepUpDecisionRecord] = []
        for items in self._decisions.values():
            all_records.extend(items)
        return sorted(all_records, key=lambda d: d.timestamp)

    def evaluate(
        self,
        assessment: CorrelatorAssessmentInput | dict[str, Any] | Any,
        *,
        now: datetime | None = None,
    ) -> StepUpDecisionRecord:
        """Evaluate a CorrelatorAssessment against playbooks and emit an auditable decision."""
        parsed = (
            assessment
            if isinstance(assessment, CorrelatorAssessmentInput)
            else CorrelatorAssessmentInput.model_validate(
                assessment if isinstance(assessment, dict) else assessment.model_dump()
            )
        )

        eval_time = now or datetime.now(UTC)
        raw_signals = self._store.query_raw_signals(account_id=parsed.account_id, now=eval_time)

        if parsed.contributing_signals:
            id_set = set(parsed.contributing_signals)
            relevant = [s for s in raw_signals if str(_attr(s, "signal_id")) in id_set]
            if not relevant:
                relevant = raw_signals
        else:
            relevant = raw_signals

        channels = {str(_attr(s, "channel")) for s in relevant if _attr(s, "channel")}
        signal_types = [
            str(_attr(s, "signal_type")) for s in relevant if _attr(s, "signal_type")
        ]
        entities = _extract_entities(relevant)
        contributing_ids = parsed.contributing_signals or [
            str(_attr(s, "signal_id")) for s in relevant if _attr(s, "signal_id")
        ]

        ctx = PlaybookEvaluationContext(
            account_id=parsed.account_id,
            trail_score=parsed.trail_score,
            stage=parsed.stage,
            channel_count=min(4, len(channels)),
            ring_id=parsed.ring_id,
            matched_confirmed_patterns=parsed.matched_confirmed_patterns,
            signal_types=signal_types,
            entities=entities,
        )
        match = self._registry.evaluate(ctx)

        record = StepUpDecisionRecord(
            assessment_id=parsed.assessment_id,
            account_id=parsed.account_id,
            trail_score=parsed.trail_score,
            stage=parsed.stage,
            decision=match.action,
            playbook_rule_id=match.rule_id,
            reason=match.reason,
            contributing_signals=contributing_ids,
            matched_confirmed_patterns=parsed.matched_confirmed_patterns,
            ring_id=parsed.ring_id,
            timestamp=eval_time,
        )
        self._persist_decision(record, assessment)
        return record
