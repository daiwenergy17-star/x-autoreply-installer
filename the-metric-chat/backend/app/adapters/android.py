from typing import Any

from .base import (
    PlatformAdapter,
    UnifiedMessage
)


class AndroidNotificationAdapter(PlatformAdapter):

    platform = "android"

    def validate_payload(
        self,
        payload: dict[str, Any]
    ) -> bool:

        required = [
            "package_name",
            "title",
            "text"
        ]

        return all(
            key in payload
            for key in required
        )

    def normalize(
        self,
        payload: dict[str, Any]
    ) -> UnifiedMessage:

        if not self.validate_payload(payload):
            raise ValueError(
                "Invalid Android notification payload"
            )

        return UnifiedMessage(
            platform="android",

            platform_message_id=payload.get(
                "notification_id"
            ),

            conversation_id=payload.get(
                "conversation_id"
            ),

            sender_name=payload.get(
                "sender_name"
            ) or payload["title"],

            content=payload["text"],

            direction="inbound",

            source_type="notification",

            message_type=payload.get(
                "message_type",
                "text"
            ),

            reply_supported=bool(
                payload.get("reply_supported", False)
            ),

            raw_metadata={
                "package_name": payload["package_name"],
                "notification_id": payload.get(
                    "notification_id"
                ),
                "notification_title": payload["title"]
            }
        )
