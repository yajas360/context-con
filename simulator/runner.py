"""Deterministic scenario loader and instant/stepped playback runner."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

from .schemas import ChannelEvent, ScenarioDefinition, StepExecutionResult

DEFAULT_FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
EventHandler = Callable[[ChannelEvent], Any]


class PlaybackSession:
    """Stateful step-by-step playback session for live UI demos and tests."""

    def __init__(
        self,
        scenario: ScenarioDefinition,
        handler: EventHandler | None = None,
    ) -> None:
        self._scenario = scenario
        self._handler = handler
        self._cursor = 0
        self._results: list[StepExecutionResult] = []

    @property
    def scenario(self) -> ScenarioDefinition:
        return self._scenario

    @property
    def cursor(self) -> int:
        return self._cursor

    @property
    def total_steps(self) -> int:
        return len(self._scenario.events)

    @property
    def is_complete(self) -> bool:
        return self._cursor >= len(self._scenario.events)

    @property
    def results(self) -> list[StepExecutionResult]:
        return list(self._results)

    def remaining(self) -> int:
        """Return number of unplayed events remaining in the session."""
        return max(0, len(self._scenario.events) - self._cursor)

    def step_next(self) -> StepExecutionResult | None:
        """Emit the next event in the scenario or return None if finished."""
        if self.is_complete:
            return None
        event = self._scenario.events[self._cursor]
        output = self._handler(event) if self._handler is not None else None
        result = StepExecutionResult(
            step_index=self._cursor,
            total_steps=self.total_steps,
            scenario_id=self._scenario.scenario_id,
            event=event,
            handler_output=output,
        )
        self._results.append(result)
        self._cursor += 1
        return result

    def run_remaining(self) -> list[StepExecutionResult]:
        """Replay all remaining events in order and return their results."""
        emitted: list[StepExecutionResult] = []
        while not self.is_complete:
            step = self.step_next()
            if step is not None:
                emitted.append(step)
        return emitted

    def reset(self) -> None:
        """Reset playback cursor and collected results to the start."""
        self._cursor = 0
        self._results.clear()


class ScenarioRunner:
    """Loads validated YAML scenario fixtures and executes instant or stepped replays."""

    def __init__(self, fixtures_dir: Path | str = DEFAULT_FIXTURES_DIR) -> None:
        self._fixtures_dir = Path(fixtures_dir)

    def list_scenarios(self) -> list[str]:
        """Return sorted scenario IDs available in the fixtures directory."""
        if not self._fixtures_dir.exists():
            return []
        return sorted(p.stem for p in self._fixtures_dir.glob("*.yaml"))

    def load_scenario(self, scenario_id: str) -> ScenarioDefinition:
        """Load and schema-validate a scenario fixture by ID."""
        fixture_path = self._fixtures_dir / f"{scenario_id}.yaml"
        if not fixture_path.exists():
            raise KeyError(f"Unknown scenario_id: {scenario_id}")
        raw = yaml.safe_load(fixture_path.read_text(encoding="utf-8"))
        return ScenarioDefinition.model_validate(raw)

    def start_session(
        self,
        scenario_id: str,
        handler: EventHandler | None = None,
    ) -> PlaybackSession:
        """Create a step-by-step PlaybackSession for the requested scenario."""
        scenario = self.load_scenario(scenario_id)
        return PlaybackSession(scenario, handler=handler)

    def run_instant(
        self,
        scenario_id: str,
        handler: EventHandler | None = None,
    ) -> list[StepExecutionResult]:
        """Execute all scenario events deterministically in a single pass."""
        session = self.start_session(scenario_id, handler=handler)
        return session.run_remaining()
