from typing import Any

from .base import (
    PlatformAdapter,
    UnifiedMessage
)


class MetaAdapter(PlatformAdapter):

    platform = "messenger"

    supported_platforms = (
        "messenger",
        "instagram",
        "whatsapp"
    )

    def validate_payload(
        self,
        payload: dict[str, Any]
    ) -> bool:

        return (
            payload.get("platform") in self.supported_platforms
            and isinstance(payload.get("message"), dict)
            and isinstance(payload.get("sender"), dict)
        )

    def normalize(
        self,
        payload: dict[str, Any]
    ) -> UnifiedMessage:

        if not self.validate_payload(payload):
            raise ValueError(
                "Invalid Meta messaging payload"
            )

        platform = payload["platform"]
        message = payload["message"]
        sender = payload["sender"]

        content = (
            message.get("text")
            or message.get("caption")
            or ""
        )

        return UnifiedMessage(
            platform=platform,

            platform_message_id=message.get("id"),

            conversation_id=payload.get(
                "conversation_id"
            ),

            sender_id=sender.get("id"),

            sender_name=sender.get(
                "name"
            ) or "Meta User",

            content=content,

            direction="inbound",

            source_type="api",

            message_type=(
                "text" if message.get("text")
                else "media"
            ),

            reply_supported=bool(
                payload.get("reply_supported", False)
            ),

            raw_metadata={
                "platform": platform,
                "message_id": message.get("id"),
                "sender_id": sender.get("id")
            }
        )
