"""Gemini adapter against a mocked HTTP layer: no network, no real key."""

import math

import pytest
import requests

from ai.providers import ChatMessage, ProviderError, RateLimitError
from ai.providers.gemini import API_BASE, GeminiClient, GeminiEmbeddingProvider, GeminiLLMProvider

KEY = "test-secret-key"


class FakeResponse:
    def __init__(self, status_code=200, payload=None, headers=None):
        self.status_code = status_code
        self._payload = payload or {}
        self.headers = headers or {}

    def json(self):
        return self._payload


def embeddings_payload(count, dims=4, value=3.0):
    return {"embeddings": [{"values": [value] + [0.0] * (dims - 2) + [4.0]} for _ in range(count)]}


@pytest.fixture
def http(monkeypatch):
    """Queue of responses for requests.post; records every call."""
    state = {"responses": [], "calls": []}

    def post(url, json=None, headers=None, timeout=None):
        state["calls"].append({"url": url, "json": json, "headers": headers, "timeout": timeout})
        response = state["responses"].pop(0)
        if isinstance(response, Exception):
            raise response
        if callable(response):
            return response(json)
        return response

    monkeypatch.setattr("ai.providers.gemini.requests.post", post)
    return state


def make_provider(dims=4, retries=2, sleeps=None):
    sleeps = [] if sleeps is None else sleeps
    client = GeminiClient(KEY, timeout=5, max_retries=retries, sleep=sleeps.append)
    return GeminiEmbeddingProvider(api_key=KEY, model="gemini-embedding-001", dimensions=dims, client=client)


def test_document_embedding_request_shape(http):
    http["responses"].append(FakeResponse(payload=embeddings_payload(2)))

    vectors = make_provider().embed_documents(["first", "second"])

    call = http["calls"][0]
    assert call["url"] == f"{API_BASE}/models/gemini-embedding-001:batchEmbedContents"
    assert call["headers"]["x-goog-api-key"] == KEY
    assert KEY not in call["url"]
    assert call["timeout"] == 5
    first = call["json"]["requests"][0]
    assert first == {
        "model": "models/gemini-embedding-001",
        "content": {"parts": [{"text": "first"}]},
        "taskType": "RETRIEVAL_DOCUMENT",
        "outputDimensionality": 4,
    }
    assert len(vectors) == 2


def test_query_uses_retrieval_query_task_and_vectors_are_normalized(http):
    http["responses"].append(FakeResponse(payload=embeddings_payload(1)))

    vector = make_provider().embed_query("how do I return an item?")

    assert http["calls"][0]["json"]["requests"][0]["taskType"] == "RETRIEVAL_QUERY"
    assert vector == pytest.approx([0.6, 0.0, 0.0, 0.8])
    assert math.isclose(sum(v * v for v in vector), 1.0)


def test_texts_are_sent_in_batches(http, settings):
    settings.EMBEDDING_BATCH_SIZE = 2
    http["responses"].extend(
        lambda body: FakeResponse(payload=embeddings_payload(len(body["requests"]))) for _ in range(3)
    )

    vectors = make_provider().embed_documents(["a", "b", "c", "d", "e"])

    assert [len(call["json"]["requests"]) for call in http["calls"]] == [2, 2, 1]
    assert len(vectors) == 5


def test_rate_limit_is_retried_with_backoff(http):
    sleeps = []
    http["responses"].extend(
        [
            FakeResponse(429, headers={"Retry-After": "7"}),
            FakeResponse(503),
            FakeResponse(payload=embeddings_payload(1)),
        ]
    )

    make_provider(sleeps=sleeps).embed_query("hi")

    assert len(http["calls"]) == 3
    assert sleeps == [7, 4]


def test_retries_stop_when_the_time_budget_is_used_up(http):
    now = [0.0]
    sleeps = []

    def sleep(seconds):
        sleeps.append(seconds)
        now[0] += seconds

    http["responses"].extend(FakeResponse(429, headers={"Retry-After": "30"}) for _ in range(5))
    client = GeminiClient(KEY, timeout=5, max_retries=4, sleep=sleep, clock=lambda: now[0], retry_budget=45)

    with pytest.raises(RateLimitError):
        client.post("models/x:generateContent", {})

    # One 30 s wait fits into 45 s; a second one would not, so the error comes after two attempts.
    assert sleeps == [30]
    assert len(http["calls"]) == 2


def test_persistent_rate_limit_raises_friendly_error(http):
    http["responses"].extend(FakeResponse(429) for _ in range(3))

    with pytest.raises(RateLimitError) as exc:
        make_provider().embed_query("hi")

    assert "quota" in str(exc.value)
    assert KEY not in str(exc.value)


def test_client_error_is_not_retried_and_shows_api_message(http):
    http["responses"].append(FakeResponse(400, payload={"error": {"message": "API key not valid."}}))

    with pytest.raises(ProviderError, match="API key not valid") as exc:
        make_provider().embed_query("hi")

    assert len(http["calls"]) == 1
    assert KEY not in str(exc.value)


def test_network_errors_are_retried_then_reported(http):
    http["responses"].extend(requests.ConnectionError(f"failed to reach host with {KEY}") for _ in range(3))

    with pytest.raises(ProviderError, match="unreachable") as exc:
        make_provider().embed_query("hi")

    assert KEY not in str(exc.value)


def test_wrong_vector_size_is_rejected(http):
    http["responses"].append(FakeResponse(payload=embeddings_payload(1, dims=8)))

    with pytest.raises(ProviderError, match="expected 4"):
        make_provider(dims=4).embed_query("hi")


def make_llm():
    client = GeminiClient(KEY, timeout=5, max_retries=0, sleep=lambda seconds: None)
    return GeminiLLMProvider(api_key=KEY, model="gemini-2.5-flash", client=client)


def test_chat_request_shape_and_answer_text(http, settings):
    settings.LLM_TEMPERATURE = 0.2
    settings.LLM_MAX_OUTPUT_TOKENS = 512
    http["responses"].append(
        FakeResponse(
            payload={
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {"text": "internal reasoning", "thought": True},
                                {"text": "Returns within 30 days "},
                                {"text": "[1]."},
                            ]
                        },
                        "finishReason": "STOP",
                    }
                ]
            }
        )
    )

    response = make_llm().generate(
        "RULES",
        [
            ChatMessage(role="user", content="first question"),
            ChatMessage(role="assistant", content="first answer"),
            ChatMessage(role="user", content="second question"),
        ],
    )

    call = http["calls"][0]
    assert call["url"] == f"{API_BASE}/models/gemini-2.5-flash:generateContent"
    assert call["headers"]["x-goog-api-key"] == KEY
    body = call["json"]
    assert body["systemInstruction"] == {"parts": [{"text": "RULES"}]}
    assert [c["role"] for c in body["contents"]] == ["user", "model", "user"]
    assert body["generationConfig"] == {"temperature": 0.2, "maxOutputTokens": 512}
    assert response.text == "Returns within 30 days [1]."
    assert response.model == "gemini-2.5-flash"


def test_blocked_prompt_raises_provider_error(http):
    http["responses"].append(FakeResponse(payload={"promptFeedback": {"blockReason": "SAFETY"}}))

    with pytest.raises(ProviderError, match="blocked"):
        make_llm().generate("RULES", [ChatMessage(role="user", content="hi")])


def test_empty_answer_raises_provider_error(http):
    http["responses"].append(FakeResponse(payload={"candidates": [{"content": {"parts": []}, "finishReason": "MAX_TOKENS"}]}))

    with pytest.raises(ProviderError, match="MAX_TOKENS"):
        make_llm().generate("RULES", [ChatMessage(role="user", content="hi")])


def test_missing_embeddings_are_rejected(http):
    http["responses"].append(FakeResponse(payload={"embeddings": []}))

    with pytest.raises(ProviderError, match="unexpected number"):
        make_provider().embed_documents(["a"])
