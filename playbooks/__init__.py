"""Trail playbooks package: YAML threshold rules and auditable reason templates."""

from .loader import DEFAULT_PLAYBOOK_PATH, PlaybookRegistry, load_playbooks, render_reason
from .models import (
    PlaybookAction,
    PlaybookConfig,
    PlaybookEvaluationContext,
    PlaybookMatchResult,
    PlaybookRule,
    PlaybookRuleUpdate,
    TakeoverStage,
)

__all__ = [
    "DEFAULT_PLAYBOOK_PATH",
    "PlaybookAction",
    "PlaybookConfig",
    "PlaybookEvaluationContext",
    "PlaybookMatchResult",
    "PlaybookRegistry",
    "PlaybookRule",
    "PlaybookRuleUpdate",
    "TakeoverStage",
    "load_playbooks",
    "render_reason",
]
