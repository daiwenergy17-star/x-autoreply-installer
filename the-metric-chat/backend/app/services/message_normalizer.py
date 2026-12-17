from app.adapters.base import (
    UnifiedMessage,
    PlatformAdapter
)


class MessageNormalizer:

    def normalize(
        self,
        adapter: PlatformAdapter,
        payload: dict
    ) -> UnifiedMessage:

        if not adapter.validate_payload(payload):
            raise ValueError(
                f"Invalid payload from {adapter.platform}"
            )

        message = adapter.normalize(payload)

        supported_platforms = getattr(
            adapter,
            "supported_platforms",
            (adapter.platform,)
        )

        if message.platform not in supported_platforms:
            raise ValueError(
                "Platform mismatch"
            )

        if not message.content.strip():
            raise ValueError(
                "Message content cannot be empty"
            )

        return message
