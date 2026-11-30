import pytest
from django.core.exceptions import ImproperlyConfigured

from ai.providers import ChatMessage, get_embedding_provider, get_llm_provider
from ai.providers.anthropic import AnthropicLLMProvider
from ai.providers.gemini import GeminiEmbeddingProvider, GeminiLLMProvider
from ai.providers.openai import OpenAIEmbeddingProvider, OpenAILLMProvider


@pytest.mark.parametrize(
    ("provider", "key_setting", "expected"),
    [
        ("gemini", "GEMINI_API_KEY", GeminiLLMProvider),
        ("openai", "OPENAI_API_KEY", OpenAILLMProvider),
        ("anthropic", "ANTHROPIC_API_KEY", AnthropicLLMProvider),
    ],
)
def test_llm_provider_is_chosen_by_settings(settings, provider, key_setting, expected):
    settings.LLM_PROVIDER = provider
    settings.LLM_MODEL = "some-model"
    setattr(settings, key_setting, "test-key")

    llm = get_llm_provider()

    assert isinstance(llm, expected)
    assert llm.model == "some-model"


@pytest.mark.parametrize(
    ("provider", "key_setting", "expected"),
    [
        ("gemini", "GEMINI_API_KEY", GeminiEmbeddingProvider),
        ("openai", "OPENAI_API_KEY", OpenAIEmbeddingProvider),
    ],
)
def test_embedding_provider_is_chosen_by_settings(settings, provider, key_setting, expected):
    settings.EMBEDDING_PROVIDER = provider
    settings.EMBEDDING_DIMENSIONS = 768
    setattr(settings, key_setting, "test-key")

    embedder = get_embedding_provider()

    assert isinstance(embedder, expected)
    assert embedder.dimensions == 768


def test_unknown_provider_is_rejected(settings):
    settings.LLM_PROVIDER = "nope"

    with pytest.raises(ImproperlyConfigured, match="Unknown LLM provider"):
        get_llm_provider()


def test_anthropic_cannot_be_embedding_provider(settings):
    settings.EMBEDDING_PROVIDER = "anthropic"
    settings.ANTHROPIC_API_KEY = "test-key"

    with pytest.raises(ImproperlyConfigured, match="Unknown embedding provider"):
        get_embedding_provider()


def test_missing_api_key_is_rejected(settings):
    settings.LLM_PROVIDER = "gemini"

    with pytest.raises(ImproperlyConfigured, match="GEMINI_API_KEY"):
        get_llm_provider()


def test_api_key_is_not_in_repr(settings):
    settings.LLM_PROVIDER = "gemini"
    settings.GEMINI_API_KEY = "secret-test-key"

    assert "secret-test-key" not in repr(get_llm_provider())


def test_unimplemented_adapters_make_no_api_calls(settings):
    settings.OPENAI_API_KEY = "test-key"
    settings.LLM_PROVIDER = "openai"

    with pytest.raises(NotImplementedError):
        get_llm_provider().generate("rules", [ChatMessage(role="user", content="hi")])


def test_embedding_identity_includes_provider_model_and_size(settings):
    settings.GEMINI_API_KEY = "test-key"
    settings.EMBEDDING_PROVIDER = "gemini"
    settings.EMBEDDING_MODEL = "gemini-embedding-001"
    settings.EMBEDDING_DIMENSIONS = 768

    assert get_embedding_provider().identity == "gemini:gemini-embedding-001:768"
