from .base import ChatMessage, EmbeddingProvider, LLMProvider, LLMResponse

# Stubs: the real Google Gemini API calls are added in stages 3 (embeddings) and 4 (chat).


class GeminiLLMProvider(LLMProvider):
    name = "gemini"

    def generate(self, system_prompt: str, messages: list[ChatMessage]) -> LLMResponse:
        raise NotImplementedError("Gemini chat is implemented in stage 4")


class GeminiEmbeddingProvider(EmbeddingProvider):
    name = "gemini"

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        raise NotImplementedError("Gemini embeddings are implemented in stage 3")

    def embed_query(self, text: str) -> list[float]:
        raise NotImplementedError("Gemini embeddings are implemented in stage 3")
