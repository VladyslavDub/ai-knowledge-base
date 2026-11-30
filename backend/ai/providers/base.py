from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Literal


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

    @abstractmethod
    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        """Embed document chunks for storage. Each vector has `self.dimensions` floats."""

    @abstractmethod
    def embed_query(self, text: str) -> list[float]:
        """Embed a user question for similarity search."""

    def __repr__(self):
        return f"<{type(self).__name__} model={self.model!r} dimensions={self.dimensions}>"
