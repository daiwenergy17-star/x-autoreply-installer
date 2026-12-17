from abc import ABC, abstractmethod

from .engine import ai_engine


class AIProvider(ABC):

    @abstractmethod
    def generate(
        self,
        task: str,
        content: str,
        language: str = "th"
    ) -> dict:
        pass


class LocalProvider(AIProvider):

    def generate(
        self,
        task: str,
        content: str,
        language: str = "th"
    ) -> dict:

        return ai_engine.process(
            task=task,
            content=content,
            language=language
        )


class ProviderManager:

    def __init__(self):
        self.providers = {
            "local": LocalProvider()
        }

        self.active_provider = "local"

    def get_provider(self):
        return self.providers.get(
            self.active_provider
        )

    def generate(
        self,
        task: str,
        content: str,
        language: str = "th"
    ) -> dict:

        provider = self.get_provider()

        if provider is None:
            raise RuntimeError(
                "AI Provider is not available"
            )

        return provider.generate(
            task=task,
            content=content,
            language=language
        )


provider_manager = ProviderManager()
