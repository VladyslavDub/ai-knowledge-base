"""AI provider layer.

The rest of the app talks only to `LLMProvider` / `EmbeddingProvider` from `ai.providers`;
the concrete vendor (Gemini, OpenAI, Anthropic...) is chosen by settings, so a client
can switch providers by changing environment variables only.
"""
