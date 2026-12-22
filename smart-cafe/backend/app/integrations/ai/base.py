"""AI provider adapter interface (customer assistant only)."""

from abc import ABC, abstractmethod


class AIProviderError(Exception):
    """The AI provider failed or returned an unusable response."""


class AIProvider(ABC):
    name: str

    @abstractmethod
    def generate(self, system_prompt: str, messages: list[dict[str, str]]) -> str:
        """Return the assistant reply for the conversation (messages: [{role, content}])."""
