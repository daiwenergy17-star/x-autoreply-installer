from typing import Any

from .base import (
    PlatformAdapter,
    UnifiedMessage
)


class LineAdapter(PlatformAdapter):

    platform = "line"

    def validate_payload(
        self,
        payload: dict[str, Any]
    ) -> bool:

        return (
            payload.get("type") == "message"
            and isinstance(payload.get("message"), dict)
            and isinstance(payload.get("source"), dict)
            and "text" in payload["message"]
        )

    def normalize(
        self,
        payload: dict[str, Any]
    ) -> UnifiedMessage:

        if not self.validate_payload(payload):
            raise ValueError(
                "Invalid LINE webhook payload"
            )

        source = payload["source"]
        message = payload["message"]

        return UnifiedMessage(
            platform="line",

            platform_message_id=message.get("id"),

            conversation_id=(
                source.get("groupId")
                or source.get("roomId")
                or source.get("userId")
            ),

            sender_id=source.get("userId"),

            sender_name=source.get(
                "displayName",
                "LINE User"
            ),

            content=message.get("text", ""),

            direction="inbound",

            source_type="api",

            message_type=message.get("type", "text"),

            reply_supported=bool(
                payload.get("replyToken")
            ),

            raw_metadata={
                "webhook_event_type": payload.get("type"),
                "reply_token_available": bool(
                    payload.get("replyToken")
                ),
                "source_type": source.get("type")
            }
        )
