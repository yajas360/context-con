"""Support & Reset Detection Agent for Trail."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

from .schemas import (
    ChannelEvent,
    RiskSignal,
    SharedMemoryProtocol,
    SignalEntities,
)

WATCHED_EVENT_TYPES = {
    "password_reset": "password_reset",
    "password_reset_request": "password_reset",
    "contact_detail_change": "contact_detail_change",
    "email_change": "contact_detail_change",
    "phone_change": "contact_detail_change",
    "mfa_reset": "contact_detail_change",
}

DEFAULT_LOOKBACK_SECONDS = 3600


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def normalize_contact_hash(
    contact_hash: str | None = None,
    contact_value: str | None = None,
) -> str | None:
    """Return a normalized sha256 contact hash without storing raw PII."""
    if contact_hash:
        return contact_hash if contact_hash.startswith("sha256:") else f"sha256:{contact_hash}"
    if contact_value:
        digest = hashlib.sha256(contact_value.strip().lower().encode("utf-8")).hexdigest()
        return f"sha256:{digest}"
    return None


def _coerce_for_memory(signal: RiskSignal) -> Any:
    """Convert to memory.RawSignal when the shared memory package is available."""
    try:
        from memory import RawSignal  # type: ignore[import-not-found]

        return RawSignal.model_validate(signal.model_dump())
    except ImportError:
        return signal


def _signal_attr(sig: Any, attr: str, default: Any = None) -> Any:
    if isinstance(sig, dict):
        return sig.get(attr, default)
    return getattr(sig, attr, default)


class SupportResetAgent:
    """Watches password-reset requests and contact-detail changes against prior trail context."""

    channel = "support_reset"

    def __init__(
        self,
        store: SharedMemoryProtocol,
        *,
        lookback_seconds: int = DEFAULT_LOOKBACK_SECONDS,
        ttl_seconds: int = 86400,
    ) -> None:
        self._store = store
        self._lookback_seconds = lookback_seconds
        self._ttl_seconds = ttl_seconds

    def _recent_cross_channel_signals(
        self,
        account_id: str,
        now: datetime,
    ) -> list[Any]:
        cutoff = _ensure_utc(now) - timedelta(seconds=self._lookback_seconds)
        prior: list[Any] = []
        for ch in ("login", "device", "support_reset"):
            signals = self._store.query_raw_signals(account_id=account_id, channel=ch, now=now)
            for sig in signals:
                ts = _ensure_utc(_signal_attr(sig, "timestamp", now))
                if ts >= cutoff:
                    prior.append(sig)
        return prior

    def _confirmed_pattern_hits(
        self,
        ip: str | None,
        device_fingerprint: str | None,
    ) -> list[str]:
        matcher = getattr(self._store, "match_confirmed_patterns", None)
        if not callable(matcher):
            return []
        matches = matcher(
            device_fingerprints=[device_fingerprint] if device_fingerprint else None,
            ips=[ip] if ip else None,
        )
        return [str(_signal_attr(m, "pattern_id", "unknown")) for m in matches]

    def process(self, event: ChannelEvent | dict[str, Any]) -> RiskSignal | None:
        """Evaluate a support/reset channel event and emit a RiskSignal only on risk."""
        evt = event if isinstance(event, ChannelEvent) else ChannelEvent.model_validate(event)
        if evt.channel != self.channel:
            return None

        signal_type = WATCHED_EVENT_TYPES.get(evt.event_type)
        if signal_type is None:
            return None

        now = _ensure_utc(evt.timestamp)
        prior_signals = self._recent_cross_channel_signals(evt.account_id, now)
        login_signals = [s for s in prior_signals if _signal_attr(s, "channel") == "login"]
        device_signals = [s for s in prior_signals if _signal_attr(s, "channel") == "device"]
        reset_signals = [s for s in prior_signals if _signal_attr(s, "channel") == "support_reset"]
        confirmed_hits = self._confirmed_pattern_hits(evt.ip, evt.device_fingerprint)

        known_device = bool(evt.metadata.get("known_device", False))
        mfa_verified = bool(evt.metadata.get("mfa_verified", False))
        rapid_reset = len(reset_signals) > 0

        # Routine, verified self-service password reset with no prior anomalies is benign noise.
        if (
            signal_type == "password_reset"
            and known_device
            and mfa_verified
            and not login_signals
            and not device_signals
            and not reset_signals
            and not confirmed_hits
        ):
            return None

        base_severity = 0.45 if signal_type == "contact_detail_change" else 0.25
        severity = base_severity

        if login_signals:
            severity += 0.22
        if device_signals:
            severity += 0.22
        if rapid_reset:
            severity += 0.15
        if not known_device and evt.device_fingerprint:
            severity += 0.08
        if confirmed_hits:
            severity += 0.25

        severity = round(min(1.0, max(0.0, severity)), 2)

        contact_hash = normalize_contact_hash(
            contact_hash=evt.contact_hash or evt.metadata.get("contact_hash"),
            contact_value=evt.contact_value or evt.metadata.get("new_contact"),
        )
        entities = SignalEntities(
            ip=evt.ip,
            asn=evt.asn,
            device_fingerprint=evt.device_fingerprint,
            contact_hash=contact_hash,
        )
        evidence: dict[str, Any] = {
            "event_type": evt.event_type,
            "known_device": known_device,
            "mfa_verified": mfa_verified,
            "prior_login_signal_ids": [
                str(_signal_attr(s, "signal_id")) for s in login_signals
            ],
            "prior_device_signal_ids": [
                str(_signal_attr(s, "signal_id")) for s in device_signals
            ],
            "prior_reset_signal_ids": [
                str(_signal_attr(s, "signal_id")) for s in reset_signals
            ],
            "matched_confirmed_patterns": confirmed_hits,
            "elevated_by_cross_channel_context": bool(login_signals or device_signals),
        }
        if "change_field" in evt.metadata:
            evidence["change_field"] = evt.metadata["change_field"]

        signal = RiskSignal(
            account_id=evt.account_id,
            channel=self.channel,
            signal_type=signal_type,
            severity=severity,
            entities=entities,
            evidence=evidence,
            timestamp=now,
            ttl_seconds=self._ttl_seconds,
        )
        stored = _coerce_for_memory(signal)
        self._store.write_raw_signal(stored)
        return signal
