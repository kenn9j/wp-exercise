"""Turn event: one line of input, same shape for batch history and live replay."""
from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_validator


class Channel(StrEnum):
    chat = "chat"
    phone = "phone"
    branch = "branch"


class Speaker(StrEnum):
    customer = "customer"
    agent = "agent"


class TurnEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    turn_id: str = Field(min_length=1)
    conversation_id: str = Field(min_length=1)
    customer_id: str = Field(min_length=1)
    event_ts: AwareDatetime
    channel: Channel
    speaker: Speaker
    text: str
    schema_version: Literal[1]

    @field_validator("event_ts")
    @classmethod
    def _to_utc(cls, v: datetime) -> datetime:
        return v.astimezone(UTC)
