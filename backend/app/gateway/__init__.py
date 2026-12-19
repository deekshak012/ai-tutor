"""The model gateway: every model call in the app goes through here.

Typical use from an agent or workflow:

    gateway = get_gateway()
    completion = gateway.complete(
        caller="tutor",
        prompt_ref=PromptRef("tutor.reply", "3"),
        tier=Tier.FAST,
        messages=[...],
    )
"""

from app.gateway.errors import (
    GatewayError,
    InvalidRequestError,
    ModelAccessError,
    ModelTimeoutError,
    ModelUnavailableError,
)
from app.gateway.gateway import Gateway, get_gateway, log_call_record
from app.gateway.tiers import TIER_POLICIES, Tier, TierPolicy
from app.gateway.types import CallRecord, CallRecorder, Completion, Message, PromptRef

__all__ = [
    "TIER_POLICIES",
    "CallRecord",
    "CallRecorder",
    "Completion",
    "Gateway",
    "GatewayError",
    "InvalidRequestError",
    "Message",
    "ModelAccessError",
    "ModelTimeoutError",
    "ModelUnavailableError",
    "PromptRef",
    "Tier",
    "TierPolicy",
    "get_gateway",
    "log_call_record",
]
