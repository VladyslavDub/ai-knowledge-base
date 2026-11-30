import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


class ProviderError(Exception):
    """The AI provider failed. The message is safe to show users: it never contains keys."""


class RateLimitError(ProviderError):
    """The provider's quota or rate limit was hit even after retries."""


def normalize(vector):
    """Scale to unit length so cosine similarity is comparable across providers and models."""
    norm = math.sqrt(sum(value * value for value in vector))
    return [value / norm for value in vector] if norm else list(vector)


@dataclass(frozen=True)
class ChatMessage:
    role: Literal["user", "assistant"]
    content: str


@dataclass(frozen=True)
class LLMResponse:
    text: str
    model: str


class LLMProvider(ABC):
    """Generates an answer from a system prompt and a conversation."""

    name: str

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    @abstractmethod
    def generate(self, system_prompt: str, messages: list[ChatMessage]) -> LLMResponse:
        """Return the model's reply to the last message.

        The system prompt carries the rules; retrieved document text is passed as
        untrusted context inside the messages and must never override those rules.
        """

    def __repr__(self):
        # Never include the API key in reprs, logs or error messages.
        return f"<{type(self).__name__} model={self.model!r}>"


class EmbeddingProvider(ABC):
    """Turns text into fixed-size vectors for pgvector search."""

    name: str

    def __init__(self, api_key: str, model: str, dimensions: int):
        self.api_key = api_key
        self.model = model
        self.dimensions = dimensions

    @property
    def identity(self) -> str:
        """Vectors are comparable only when this string matches (stored with every chunk)."""
        return f"{self.name}:{self.model}:{self.dimensions}"

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed document chunks for storage. Each vector has `self.dimensions` floats."""

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Embed a user question for similarity search."""

    def __repr__(self):
        return f"<{type(self).__name__} model={self.model!r} dimensions={self.dimensions}>"
