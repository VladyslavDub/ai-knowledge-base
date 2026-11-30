import hashlib
import re

import pytest
from rest_framework.test import APIClient

from ai.providers.base import EmbeddingProvider, LLMProvider, LLMResponse, normalize
from users.models import User
from workspaces.models import Membership, Workspace

PASSWORD = "Str0ng-pass-123"


@pytest.fixture(autouse=True)
def _test_settings(settings, tmp_path):
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": []}
    settings.MEDIA_ROOT = tmp_path / "media"
    # Tests never use real API keys, even if a local .env has them.
    settings.GEMINI_API_KEY = ""
    settings.OPENAI_API_KEY = ""
    settings.ANTHROPIC_API_KEY = ""


class FakeEmbeddingProvider(EmbeddingProvider):
    """Offline embeddings: a hashed bag of words, so texts sharing words are close."""

    name = "fake"

    def __init__(self, dimensions=768):
        super().__init__(api_key="unused", model="bag-of-words", dimensions=dimensions)
        self.calls = []

    def _vector(self, text):
        vector = [0.0] * self.dimensions
        for word in re.findall(r"[a-z]+", text.lower()):
            if len(word) > 2:
                slot = int(hashlib.md5(word.encode()).hexdigest(), 16) % self.dimensions
                vector[slot] += 1.0
        return normalize(vector) if any(vector) else [1.0] + [0.0] * (self.dimensions - 1)

    def embed_documents(self, texts):
        self.calls.append(("documents", list(texts)))
        return [self._vector(text) for text in texts]

    def embed_query(self, text):
        self.calls.append(("query", text))
        return self._vector(text)


@pytest.fixture(autouse=True)
def fake_embedder(monkeypatch):
    """Tests never call a real AI API: indexing and search use the offline fake."""
    embedder = FakeEmbeddingProvider()
    monkeypatch.setattr("documents.vectors.get_embedding_provider", lambda: embedder)
    return embedder


class FakeLLM(LLMProvider):
    """Records prompts; replies with `reply` (a string or a callable taking the messages)."""

    name = "fake"

    def __init__(self):
        super().__init__(api_key="unused", model="fake-llm")
        self.reply = "Items can be returned within 30 days [1]."
        self.calls = []

    def generate(self, system_prompt, messages):
        self.calls.append({"system": system_prompt, "messages": list(messages)})
        text = self.reply(messages) if callable(self.reply) else self.reply
        return LLMResponse(text=text, model=self.model)


@pytest.fixture(autouse=True)
def fake_llm(monkeypatch):
    llm = FakeLLM()
    monkeypatch.setattr("chat.services.get_llm_provider", lambda: llm)
    return llm


@pytest.fixture(autouse=True)
def _eager_celery():
    # Run tasks in-process even when REDIS_URL is set (as it is inside Docker).
    from config.celery import app

    previous = app.conf.task_always_eager
    app.conf.task_always_eager = True
    yield
    app.conf.task_always_eager = previous


def build_pdf(pages):
    """Build a small valid PDF whose pages contain the given text (one line per page)."""
    font_id = 3
    objects = {1: b"<< /Type /Catalog /Pages 2 0 R >>", font_id: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"}
    kids = []
    next_id = 4
    for text in pages:
        page_id, content_id = next_id, next_id + 1
        next_id += 2
        escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
        stream = f"BT /F1 12 Tf 72 720 Td ({escaped}) Tj ET".encode("latin-1")
        objects[content_id] = b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream)
        objects[page_id] = (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>" % (font_id, content_id)
        )
        kids.append(b"%d 0 R" % page_id)
    objects[2] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kids), len(kids))

    out = bytearray(b"%PDF-1.4\n")
    offsets = {}
    for obj_id in sorted(objects):
        offsets[obj_id] = len(out)
        out += b"%d 0 obj\n%s\nendobj\n" % (obj_id, objects[obj_id])
    xref_at = len(out)
    size = max(objects) + 1
    out += b"xref\n0 %d\n0000000000 65535 f \n" % size
    for obj_id in range(1, size):
        out += b"%010d 00000 n \n" % offsets[obj_id]
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (size, xref_at)
    return bytes(out)


@pytest.fixture
def make_user(db):
    def make(email, password=PASSWORD, **extra):
        return User.objects.create_user(email, password, **extra)

    return make


@pytest.fixture
def alice(make_user):
    return make_user("alice@test.example.com", first_name="Alice")


@pytest.fixture
def bob(make_user):
    return make_user("bob@test.example.com", first_name="Bob")


@pytest.fixture
def client_for():
    def make(user=None):
        client = APIClient()
        if user is not None:
            client.force_authenticate(user)
        return client

    return make


@pytest.fixture
def make_workspace(db):
    def make(owner, name="Acme Support", members=()):
        workspace = Workspace.objects.create(name=name, owner=owner)
        Membership.objects.create(workspace=workspace, user=owner, role=Membership.Role.OWNER)
        for member in members:
            Membership.objects.create(workspace=workspace, user=member, role=Membership.Role.MEMBER)
        return workspace

    return make
