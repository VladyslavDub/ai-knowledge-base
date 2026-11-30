"""Pick provider adapters from settings (LLM_PROVIDER, EMBEDDING_PROVIDER)."""

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

from .base import EmbeddingProvider, LLMProvider

# provider name -> (adapter class path, settings name of its API key)
LLM_PROVIDERS = {
    "gemini": ("ai.providers.gemini.GeminiLLMProvider", "GEMINI_API_KEY"),
    "openai": ("ai.providers.openai.OpenAILLMProvider", "OPENAI_API_KEY"),
    "anthropic": ("ai.providers.anthropic.AnthropicLLMProvider", "ANTHROPIC_API_KEY"),
}

EMBEDDING_PROVIDERS = {
    "gemini": ("ai.providers.gemini.GeminiEmbeddingProvider", "GEMINI_API_KEY"),
    "openai": ("ai.providers.openai.OpenAIEmbeddingProvider", "OPENAI_API_KEY"),
}


def _resolve(kind, registry, name):
    if name not in registry:
        supported = ", ".join(sorted(registry))
        raise ImproperlyConfigured(f"Unknown {kind} provider {name!r}. Supported: {supported}.")
    class_path, key_setting = registry[name]
    api_key = getattr(settings, key_setting, "")
    if not api_key:
        raise ImproperlyConfigured(f"{key_setting} must be set to use the {name!r} {kind} provider.")
    return import_string(class_path), api_key


def get_llm_provider() -> LLMProvider:
    provider_class, api_key = _resolve("LLM", LLM_PROVIDERS, settings.LLM_PROVIDER)
    return provider_class(api_key=api_key, model=settings.LLM_MODEL)


def get_embedding_provider() -> EmbeddingProvider:
    provider_class, api_key = _resolve("embedding", EMBEDDING_PROVIDERS, settings.EMBEDDING_PROVIDER)
    return provider_class(
        api_key=api_key,
        model=settings.EMBEDDING_MODEL,
        dimensions=settings.EMBEDDING_DIMENSIONS,
    )
