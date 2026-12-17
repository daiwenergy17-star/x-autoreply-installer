from typing import Literal
from pydantic import BaseModel, Field


class WorkspaceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    type: Literal["personal", "business"]


class ConversationCreate(BaseModel):
    workspace_id: str
    platform: str = Field(min_length=1, max_length=40)
    title: str = Field(min_length=1, max_length=255)


class ConversationUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=255)


class ConversationPinUpdate(BaseModel):
    is_pinned: bool


class MessageCreate(BaseModel):
    sender: str = Field(min_length=1, max_length=255)
    content: str = Field(min_length=1)
    direction: Literal["inbound", "outbound"]
    source_type: Literal["api", "notification", "manual"]
from datetime import datetime
from typing import Any


class UnifiedMessageRequest(BaseModel):
    workspace_id: str = Field(min_length=1)

    platform: Literal[
        "android",
        "line",
        "telegram",
        "messenger",
        "instagram",
        "whatsapp"
    ]

    platform_message_id: str | None = None
    conversation_id: str | None = None

    sender_id: str | None = None
    sender_name: str = "Unknown"

    content: str = Field(min_length=1)

    direction: Literal[
        "inbound",
        "outbound"
    ] = "inbound"

    source_type: Literal[
        "api",
        "notification",
        "manual"
    ]

    message_type: str = "text"
    timestamp: datetime | None = None
    reply_supported: bool = False

    raw_metadata: dict[str, Any] = Field(
        default_factory=dict
    )

    conversation_title: str | None = None
