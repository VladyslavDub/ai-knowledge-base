from .base import ChatMessage, EmbeddingProvider, LLMProvider, LLMResponse

# Stubs for clients who prefer OpenAI. Not used by the free demo (Gemini).


class OpenAILLMProvider(LLMProvider):
    name = "openai"

    def generate(self, system_prompt: str, messages: list[ChatMessage]) -> LLMResponse:
        raise NotImplementedError("OpenAI chat adapter is not implemented yet")


class OpenAIEmbeddingProvider(EmbeddingProvider):
    name = "openai"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError("OpenAI embeddings adapter is not implemented yet")

    def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError("OpenAI embeddings adapter is not implemented yet")
