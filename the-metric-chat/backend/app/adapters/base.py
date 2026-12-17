from abc import ABC, abstractmethod
from datetime import datetime, timezone
from typing import Any, Literal
from pydantic import BaseModel, Field


Platform = Literal[
    "android",
    "line",
    "telegram",
    "messenger",
    "instagram",
    "whatsapp"
]

SourceType = Literal[
    "api",
    "notification",
    "manual"
]

Direction = Literal[
    "inbound",
    "outbound"
]


class UnifiedMessage(BaseModel):
    platform: Platform

    platform_message_id: str | None = None
    conversation_id: str | None = None

    sender_id: str | None = None
    sender_name: str = "Unknown"

    content: str = ""

    direction: Direction = "inbound"
    source_type: SourceType

    message_type: str = "text"

    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    reply_supported: bool = False

    raw_metadata: dict[str, Any] = Field(
        default_factory=dict
    )


class PlatformAdapter(ABC):

    platform: Platform

    @abstractmethod
    def normalize(
        self,
        payload: dict[str, Any]
    ) -> UnifiedMessage:
        pass

    @abstractmethod
    def validate_payload(
        self,
        payload: dict[str, Any]
    ) -> bool:
        pass
