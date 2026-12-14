"""Trail Support & Reset Detection Agent package."""

from .agent import SupportResetAgent, normalize_contact_hash
from .schemas import (
    ChannelEvent,
    ChannelType,
    RiskSignal,
    SharedMemoryProtocol,
    SignalEntities,
)

__all__ = [
    "ChannelEvent",
    "ChannelType",
    "RiskSignal",
    "SharedMemoryProtocol",
    "SignalEntities",
    "SupportResetAgent",
    "normalize_contact_hash",
]
