from .base import ChatMessage, LLMProvider, LLMResponse

# Stub for clients who prefer Claude. Anthropic has no embeddings API,
# so it can be the LLM provider only; pair it with another EMBEDDING_PROVIDER.


class AnthropicLLMProvider(LLMProvider):
    name = "anthropic"

    def generate(self, system_prompt: str, messages: list[ChatMessage]) -> LLMResponse:
        raise NotImplementedError("Anthropic chat adapter is not implemented yet")
