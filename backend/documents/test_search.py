import pytest
from django.core.exceptions import ImproperlyConfigured
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command

from ai.providers import ProviderError
from conftest import build_pdf
from documents.models import Document, DocumentChunk

pytestmark = pytest.mark.django_db

RETURNS = "Items can be returned within 30 days of delivery. Refunds go to the original payment method."
SHIPPING = "Shipping is free for orders over fifty dollars. Delivery takes three business days."
WARRANTY = "The warranty covers manufacturing defects for two years from purchase."


@pytest.fixture
def upload(client_for, django_capture_on_commit_callbacks):
    def do(user, workspace, name, *pages):
        if name.endswith(".pdf"):
            file = SimpleUploadedFile(name, build_pdf(list(pages)))
        else:
            file = SimpleUploadedFile(name, "\n\n".join(pages).encode())
        with django_capture_on_commit_callbacks(execute=True):
            response = client_for(user).post(
                f"/api/workspaces/{workspace.id}/documents/", {"file": file}, format="multipart"
            )
        return Document.objects.get(pk=response.data["id"])

    return do


def search(client, workspace, query, **extra):
    return client.post(f"/api/workspaces/{workspace.id}/search/", {"query": query, **extra}, format="json")


# ---------- Indexing ----------


def test_processing_stores_chunks_with_page_numbers_and_embeddings(alice, make_workspace, upload, fake_embedder):
    workspace = make_workspace(alice)

    document = upload(alice, workspace, "policies.pdf", RETURNS, SHIPPING)

    assert document.status == Document.Status.READY
    chunks = list(document.chunks.all())
    assert [(c.page_number, c.chunk_index) for c in chunks] == [(1, 0), (2, 1)]
    assert chunks[0].text == RETURNS
    assert chunks[0].workspace_id == workspace.id
    assert len(chunks[0].embedding) == 768
    assert chunks[0].embedding_model == fake_embedder.identity
    assert fake_embedder.calls == [("documents", [RETURNS, SHIPPING])]


def test_document_list_shows_chunk_count(alice, make_workspace, upload, client_for):
    workspace = make_workspace(alice)
    upload(alice, workspace, "policies.pdf", RETURNS, SHIPPING)

    response = client_for(alice).get(f"/api/workspaces/{workspace.id}/documents/")

    assert response.data["results"][0]["chunk_count"] == 2


def test_missing_ai_configuration_fails_document_with_reason(alice, make_workspace, upload, monkeypatch):
    def not_configured():
        raise ImproperlyConfigured("GEMINI_API_KEY must be set")

    monkeypatch.setattr("documents.vectors.get_embedding_provider", not_configured)
    workspace = make_workspace(alice)

    document = upload(alice, workspace, "faq.txt", SHIPPING)

    assert document.status == Document.Status.FAILED
    assert "not configured" in document.error
    assert not DocumentChunk.objects.exists()


def test_provider_error_fails_document_and_keeps_old_chunks_untouched(
    alice, make_workspace, upload, fake_embedder, monkeypatch, client_for, django_capture_on_commit_callbacks
):
    workspace = make_workspace(alice)
    document = upload(alice, workspace, "faq.txt", SHIPPING)
    Document.objects.filter(pk=document.pk).update(status=Document.Status.FAILED)

    def quota_exceeded(texts):
        raise ProviderError("Gemini rate limit or free-tier quota reached. Try again later.")

    monkeypatch.setattr(fake_embedder, "embed_documents", quota_exceeded)
    with django_capture_on_commit_callbacks(execute=True):
        client_for(alice).post(f"/api/workspaces/{workspace.id}/documents/{document.id}/reprocess/")

    document.refresh_from_db()
    assert document.status == Document.Status.FAILED
    assert document.error.startswith("Indexing failed: Gemini rate limit")
    assert document.chunks.count() == 1  # the previous index is only replaced on success


def test_reindex_command_rebuilds_chunks(alice, make_workspace, upload, fake_embedder):
    workspace = make_workspace(alice)
    document = upload(alice, workspace, "faq.txt", SHIPPING)
    DocumentChunk.objects.update(embedding_model="old:model:768")

    call_command("reindex", "--sync", stdout=open("/dev/null", "w"))  # noqa: SIM115

    document.refresh_from_db()
    assert document.status == Document.Status.READY
    assert set(document.chunks.values_list("embedding_model", flat=True)) == {fake_embedder.identity}


# ---------- Search ----------


def test_search_returns_most_relevant_chunk_first_with_citation(alice, make_workspace, upload, client_for):
    workspace = make_workspace(alice)
    upload(alice, workspace, "policies.pdf", RETURNS, SHIPPING)
    upload(alice, workspace, "warranty.txt", WARRANTY)

    response = search(client_for(alice), workspace, "How many days until refunds and returned items?")

    assert response.status_code == 200
    top = response.data["results"][0]
    assert top["document_title"] == "policies.pdf"
    assert top["page_number"] == 1
    assert top["text"] == RETURNS
    scores = [hit["score"] for hit in response.data["results"]]
    assert scores == sorted(scores, reverse=True)


def test_search_respects_top_k(alice, make_workspace, upload, client_for):
    workspace = make_workspace(alice)
    upload(alice, workspace, "policies.pdf", RETURNS, SHIPPING, WARRANTY)

    response = search(client_for(alice), workspace, "delivery", top_k=1)

    assert len(response.data["results"]) == 1


def test_search_never_returns_another_workspaces_chunks(alice, bob, make_workspace, upload, client_for):
    alice_space = make_workspace(alice, "Alice")
    bob_space = make_workspace(bob, "Bob")
    upload(alice, alice_space, "alice-shipping.txt", SHIPPING)
    upload(bob, bob_space, "bob-shipping.txt", SHIPPING)  # identical text, better match for nobody

    response = search(client_for(alice), alice_space, "free shipping delivery", top_k=20)

    titles = {hit["document_title"] for hit in response.data["results"]}
    assert titles == {"alice-shipping.txt"}


def test_outsider_cannot_search_a_workspace(alice, bob, make_workspace, upload, client_for):
    workspace = make_workspace(alice)
    upload(alice, workspace, "faq.txt", SHIPPING)

    assert search(client_for(bob), workspace, "shipping").status_code == 404
    assert search(client_for(), workspace, "shipping").status_code == 401


def test_search_ignores_documents_that_are_not_ready(alice, make_workspace, upload, client_for):
    workspace = make_workspace(alice)
    document = upload(alice, workspace, "faq.txt", SHIPPING)
    Document.objects.filter(pk=document.pk).update(status=Document.Status.PROCESSING)

    assert search(client_for(alice), workspace, "shipping").data["results"] == []


def test_search_ignores_chunks_from_another_embedding_model(alice, make_workspace, upload, client_for):
    workspace = make_workspace(alice)
    upload(alice, workspace, "faq.txt", SHIPPING)
    DocumentChunk.objects.update(embedding_model="openai:text-embedding-3-small:768")

    assert search(client_for(alice), workspace, "shipping").data["results"] == []


def test_search_validates_query(alice, make_workspace, client_for):
    workspace = make_workspace(alice)

    assert search(client_for(alice), workspace, "").status_code == 400
    assert search(client_for(alice), workspace, "x", top_k=999).status_code == 400


def test_search_reports_unavailable_provider(alice, make_workspace, client_for, fake_embedder, monkeypatch):
    def down(text):
        raise ProviderError("Gemini API is unavailable (HTTP 503). Try again later.")

    monkeypatch.setattr(fake_embedder, "embed_query", down)
    workspace = make_workspace(alice)

    response = search(client_for(alice), workspace, "shipping")

    assert response.status_code == 503
    assert "unavailable" in response.data["detail"]
