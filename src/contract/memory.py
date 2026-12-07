"""Landed rows and the per-customer memory shape (rules 6-7 in README)."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from contract.events import Channel, Speaker

FACT_INTENTS = ("change_of_circumstances", "complaint", "hardship")
RECENT_WINDOW = 3


class RawTurn(BaseModel):
    """A row of raw_turns. Timestamps are naive UTC."""
    model_config = ConfigDict(frozen=True)
    turn_id: str
    conversation_id: str
    customer_id: str
    event_ts: datetime
    landed_ts: datetime
    channel: Channel
    speaker: Speaker
    text_redacted: str


class RecentTurn(BaseModel):
    turn_id: str
    event_ts: str  # fmt_ts
    channel: Channel
    speaker: Speaker
    text_redacted: str


class KeyFact(BaseModel):
    intent: str
    turn_id: str
    event_ts: str  # fmt_ts
    text_redacted: str


class HistorySummary(BaseModel):
    intent_counts: dict[str, int] = {}
    key_facts: list[KeyFact] = []  # sorted by intent


class UserMemory(BaseModel):
    customer_id: str
    as_of_ts: str  # fmt_ts
    recent_turns: list[RecentTurn]
    history_summary: HistorySummary
