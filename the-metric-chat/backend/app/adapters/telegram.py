from typing import Any

from .base import (
    PlatformAdapter,
    UnifiedMessage
)


class TelegramAdapter(PlatformAdapter):

    platform = "telegram"

    def validate_payload(
        self,
        payload: dict[str, Any]
    ) -> bool:

        return (
            isinstance(payload.get("message"), dict)
            or isinstance(payload.get("channel_post"), dict)
        )

    def normalize(
        self,
        payload: dict[str, Any]
    ) -> UnifiedMessage:

        if not self.validate_payload(payload):
            raise ValueError(
                "Invalid Telegram update payload"
            )

        message = (
            payload.get("message")
            or payload.get("channel_post")
        )

        chat = message.get("chat", {})
        sender = message.get("from", {})

        text = (
            message.get("text")
            or message.get("caption")
            or ""
        )

        return UnifiedMessage(
            platform="telegram",

            platform_message_id=str(
                message.get("message_id", "")
            ) or None,

            conversation_id=str(
                chat.get("id", "")
            ) or None,

            sender_id=str(
                sender.get("id", "")
            ) or None,

            sender_name=(
                sender.get("first_name")
                or chat.get("title")
                or "Telegram User"
            ),

            content=text,

            direction="inbound",

            source_type="api",

            message_type=(
                "text" if message.get("text")
                else "media"
            ),

            reply_supported=bool(
                chat.get("id") is not None
                and message.get("message_id") is not None
            ),

            raw_metadata={
                "update_id": payload.get("update_id"),
                "chat_type": chat.get("type"),
                "chat_id": chat.get("id"),
                "message_id": message.get("message_id")
            }
        )
