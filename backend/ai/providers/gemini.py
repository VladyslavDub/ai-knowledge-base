"""Google Gemini adapters (REST API; the free tier is enough for the demo)."""

import logging
import time
from itertools import batched

import requests
from django.conf import settings

from .base import (
    ChatMessage,
    EmbeddingProvider,
    LLMProvider,
    LLMResponse,
    ProviderError,
    RateLimitError,
    normalize,
)

logger = logging.getLogger(__name__)

API_BASE = "https://generativelanguage.googleapis.com/v1beta"
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
MAX_BACKOFF_SECONDS = 60


class GeminiClient:
    """Minimal REST client: POST JSON with the key in a header (never in the URL), retry politely."""

    def __init__(
        self, api_key, timeout=None, max_retries=None, sleep=time.sleep, clock=time.monotonic, retry_budget=None
    ):
        self._api_key = api_key
        self.timeout = timeout or settings.AI_REQUEST_TIMEOUT
        self.max_retries = settings.AI_MAX_RETRIES if max_retries is None else max_retries
        # Retries stop once waiting longer would exceed this many seconds in total: a user waiting
        # for an answer gets a clear "try again later" instead of a request that hangs for minutes.
        self.retry_budget = settings.AI_RETRY_BUDGET_SECONDS if retry_budget is None else retry_budget
        self._sleep = sleep
        self._clock = clock

    def post(self, path, body):
        url = f"{API_BASE}/{path}"
        headers = {"x-goog-api-key": self._api_key, "Content-Type": "application/json"}
        last_status = None
        started = self._clock()
        for attempt in range(self.max_retries + 1):
            try:
                response = requests.post(url, json=body, headers=headers, timeout=self.timeout)
            except requests.RequestException:
                last_status = None
                logger.warning("Gemini request failed (attempt %s): network error", attempt + 1)
            else:
                if response.status_code == 200:
                    return response.json()
                last_status = response.status_code
                if last_status not in RETRYABLE_STATUSES:
                    raise ProviderError(f"Gemini API error {last_status}: {_error_message(response)}")
                logger.warning("Gemini request failed (attempt %s): HTTP %s", attempt + 1, last_status)
            if attempt < self.max_retries:
                delay = _backoff(attempt, response if last_status else None)
                if self._clock() - started + delay > self.retry_budget:
                    logger.warning("Gemini retries stopped: the %ss retry budget is used up", self.retry_budget)
                    break
                self._sleep(delay)

        if last_status == 429:
            raise RateLimitError("Gemini rate limit or free-tier quota reached. Try again later.")
        if last_status:
            raise ProviderError(f"Gemini API is unavailable (HTTP {last_status}). Try again later.")
        raise ProviderError("Gemini API is unreachable. Check the network and try again.")


def _backoff(attempt, response):
    retry_after = response.headers.get("Retry-After") if response is not None else None
    if retry_after and retry_after.isdigit():
        return min(int(retry_after), MAX_BACKOFF_SECONDS)
    return min(2 ** (attempt + 1), MAX_BACKOFF_SECONDS)


def _error_message(response):
    try:
        return response.json()["error"]["message"][:300]
    except (ValueError, KeyError, TypeError):
        return "unexpected response"


class GeminiLLMProvider(LLMProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, client=None):
        super().__init__(api_key, model)
        self.client = client or GeminiClient(api_key)

    def generate(self, system_prompt: str, messages: list[ChatMessage]) -> LLMResponse:
        body = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [
                {"role": "model" if m.role == "assistant" else "user", "parts": [{"text": m.content}]}
                for m in messages
            ],
            "generationConfig": {
                "temperature": settings.LLM_TEMPERATURE,
                "maxOutputTokens": settings.LLM_MAX_OUTPUT_TOKENS,
            },
        }
        data = self.client.post(f"models/{self.model}:generateContent", body)

        block_reason = (data.get("promptFeedback") or {}).get("blockReason")
        if block_reason:
            raise ProviderError(f"Gemini blocked the request ({block_reason}).")
        candidates = data.get("candidates") or []
        parts = ((candidates[0].get("content") or {}).get("parts") or []) if candidates else []
        text = "".join(part.get("text", "") for part in parts if not part.get("thought")).strip()
        if not text:
            reason = candidates[0].get("finishReason", "unknown") if candidates else "no candidates"
            raise ProviderError(f"Gemini returned an empty answer ({reason}).")
        return LLMResponse(text=text, model=self.model)


class GeminiEmbeddingProvider(EmbeddingProvider):
    name = "gemini"

    def __init__(self, api_key: str, model: str, dimensions: int, client=None):
        super().__init__(api_key, model, dimensions)
        self.client = client or GeminiClient(api_key)
        self.batch_size = min(settings.EMBEDDING_BATCH_SIZE, 100)  # API limit per batch call

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], "RETRIEVAL_QUERY")[0]

    def _embed(self, texts, task_type):
        vectors = []
        for batch in batched(texts, self.batch_size):
            body = {
                "requests": [
                    {
                        "model": f"models/{self.model}",
                        "content": {"parts": [{"text": text}]},
                        "taskType": task_type,
                        "outputDimensionality": self.dimensions,
                    }
                    for text in batch
                ]
            }
            data = self.client.post(f"models/{self.model}:batchEmbedContents", body)
            embeddings = data.get("embeddings") or []
            if len(embeddings) != len(batch):
                raise ProviderError("Gemini returned an unexpected number of embeddings.")
            for item in embeddings:
                values = item.get("values") or []
                if len(values) != self.dimensions:
                    raise ProviderError(
                        f"Gemini returned {len(values)}-dimensional vectors; expected {self.dimensions}."
                    )
                # Gemini vectors are only pre-normalized at full size, so normalize ourselves.
                vectors.append(normalize(values))
        return vectors
