from sqlalchemy import (
    Column,
    String,
    Text,
    DateTime,
    ForeignKey,
    Boolean
)
from sqlalchemy.sql import func

from .database import Base


class Workspace(Base):
    __tablename__ = "workspaces"

    id = Column(String(36), primary_key=True)
    name = Column(String(150), nullable=False)
    type = Column(String(20), nullable=False)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String(36), primary_key=True)

    workspace_id = Column(
        String(36),
        ForeignKey("workspaces.id"),
        nullable=False,
        index=True
    )

    platform = Column(String(40), nullable=False)
    title = Column(String(255), nullable=False)
    is_pinned = Column(Boolean, nullable=False, default=False, server_default="0")

    platform_conversation_id = Column(
        Text,
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )


class Message(Base):
    __tablename__ = "messages"

    id = Column(String(36), primary_key=True)

    conversation_id = Column(
        String(36),
        ForeignKey("conversations.id"),
        nullable=False,
        index=True
    )

    is_read = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0"
    )

    read_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    sender = Column(String(255), nullable=False)
    content = Column(Text, nullable=False)

    direction = Column(String(20), nullable=False)
    source_type = Column(String(30), nullable=False)

    platform_message_id = Column(
        Text,
        nullable=True
    )

    sender_id = Column(
        Text,
        nullable=True
    )

    message_type = Column(
        String(50),
        nullable=False,
        default="text",
        server_default="text"
    )

    reply_supported = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0"
    )

    raw_metadata = Column(
        Text,
        nullable=False,
        default="{}",
        server_default="{}"
    )

    platform_timestamp = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
