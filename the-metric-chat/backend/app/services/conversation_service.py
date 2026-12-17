import json
from uuid import uuid4

from sqlalchemy.orm import Session

from app.models import (
    Workspace,
    Conversation,
    Message
)

from app.adapters.base import UnifiedMessage


class ConversationService:

    def save_message(
        self,
        db: Session,
        workspace_id: str,
        unified: UnifiedMessage,
        conversation_title: str | None = None
    ):

        # 1. Validate workspace
        workspace = db.get(
            Workspace,
            workspace_id
        )

        if not workspace:
            raise ValueError("Workspace not found")

        # 2. Find existing conversation
        conversation = None

        if unified.conversation_id:
            conversation = (
                db.query(Conversation)
                .filter(
                    Conversation.workspace_id == workspace_id,
                    Conversation.platform == unified.platform,
                    Conversation.platform_conversation_id
                    == unified.conversation_id
                )
                .first()
            )

        # 3. Create conversation if missing
        if not conversation:
            conversation = Conversation(
                id=str(uuid4()),
                workspace_id=workspace_id,
                platform=unified.platform,
                title=(
                    conversation_title
                    or unified.sender_name
                    or unified.platform
                ),
                platform_conversation_id=(
                    unified.conversation_id
                )
            )

            db.add(conversation)
            db.flush()

        # 4. Prevent duplicate platform messages
        if unified.platform_message_id:
            duplicate = (
                db.query(Message)
                .filter(
                    Message.conversation_id == conversation.id,
                    Message.platform_message_id
                    == unified.platform_message_id
                )
                .first()
            )

            if duplicate:
                db.rollback()

                return {
                    "status": "duplicate",
                    "message_id": duplicate.id,
                    "conversation_id": conversation.id
                }

        # 5. Save message
        message = Message(
            id=str(uuid4()),
            conversation_id=conversation.id,
            sender=unified.sender_name,
            content=unified.content,
            direction=unified.direction,
            source_type=unified.source_type,
            platform_message_id=unified.platform_message_id,
            sender_id=unified.sender_id,
            message_type=unified.message_type,
            reply_supported=unified.reply_supported,
            raw_metadata=json.dumps(
                unified.raw_metadata,
                ensure_ascii=False,
                default=str
            ),
            platform_timestamp=unified.timestamp
        )

        db.add(message)
        db.commit()
        db.refresh(message)

        return {
            "status": "saved",
            "message_id": message.id,
            "conversation_id": conversation.id,
            "platform": unified.platform
        }
