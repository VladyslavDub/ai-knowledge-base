"""Embedding of chunks and vector search, always scoped to one workspace."""

from dataclasses import dataclass

from django.conf import settings
from django.db import connection, transaction
from pgvector.django import CosineDistance

from ai.providers import get_embedding_provider

from .chunking import chunk_pages
from .models import Document, DocumentChunk


def build_chunks(document, pages):
    """Chunk the pages and embed them. Returns unsaved DocumentChunk objects (may raise ProviderError)."""
    chunks = chunk_pages(pages, settings.CHUNK_SIZE, settings.CHUNK_OVERLAP)
    if not chunks:
        return []
    embedder = get_embedding_provider()
    vectors = embedder.embed_documents([chunk.text for chunk in chunks])
    return [
        DocumentChunk(
            document=document,
            workspace_id=document.workspace_id,
            page_number=chunk.page_number,
            chunk_index=chunk.index,
            text=chunk.text,
            embedding=vector,
            embedding_model=embedder.identity,
        )
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]


@dataclass(frozen=True)
class SearchHit:
    chunk: DocumentChunk
    score: float  # cosine similarity, 1.0 = identical meaning


def search(workspace, query, top_k=None):
    """Most similar chunks of READY documents in this workspace only."""
    top_k = min(top_k or settings.SEARCH_TOP_K, settings.SEARCH_MAX_TOP_K)
    embedder = get_embedding_provider()
    vector = embedder.embed_query(query)

    with transaction.atomic():
        if connection.vendor == "postgresql":
            # Keep scanning the HNSW index until enough rows pass the workspace filter (pgvector >= 0.8).
            with connection.cursor() as cursor:
                cursor.execute("SET LOCAL hnsw.iterative_scan = strict_order")
        rows = list(
            DocumentChunk.objects.filter(
                workspace=workspace,
                document__status=Document.Status.READY,
                embedding_model=embedder.identity,
            )
            .select_related("document")
            .annotate(distance=CosineDistance("embedding", vector))
            .order_by("distance")[:top_k]
        )
    return [SearchHit(chunk=row, score=round(1 - row.distance, 4)) for row in rows]
