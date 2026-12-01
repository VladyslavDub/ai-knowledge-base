import uuid
from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone
from pgvector.django import HnswIndex, VectorField

from workspaces.models import Workspace


def document_upload_path(instance, filename):
    """Store files under a random name: the user's filename never becomes a path on disk."""
    return f"workspaces/{instance.workspace_id}/documents/{uuid.uuid4().hex}.{instance.file_type}"


class Document(models.Model):
    class FileType(models.TextChoices):
        PDF = "pdf", "PDF"
        TXT = "txt", "Plain text"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        READY = "ready", "Ready"
        FAILED = "failed", "Failed"

    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="documents")
    title = models.CharField(max_length=255)
    file = models.FileField(upload_to=document_upload_path, max_length=255)
    file_type = models.CharField(max_length=10, choices=FileType.choices)
    size_bytes = models.PositiveBigIntegerField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    error = models.TextField(blank=True)
    page_count = models.PositiveIntegerField(null=True, blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="documents"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-created_at", "-id")

    def __str__(self):
        return self.title

    @property
    def is_busy(self):
        """Pending or processing, unless that state is stale: a run killed by a restart can be retried."""
        if self.status not in (self.Status.PENDING, self.Status.PROCESSING):
            return False
        stale_after = timedelta(seconds=settings.DOCUMENT_STALE_AFTER_SECONDS)
        return self.updated_at is None or timezone.now() - self.updated_at < stale_after


class DocumentPage(models.Model):
    """Extracted text of one page (a TXT file is a single page). Citations point here."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="pages")
    page_number = models.PositiveIntegerField()
    text = models.TextField()

    class Meta:
        ordering = ("document", "page_number")
        constraints = [
            models.UniqueConstraint(fields=("document", "page_number"), name="unique_document_page"),
        ]

    def __str__(self):
        return f"{self.document} p.{self.page_number}"


class DocumentChunk(models.Model):
    """A searchable fragment of one page with its embedding."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    # Denormalized so the vector search filters by workspace without a join.
    workspace = models.ForeignKey(Workspace, on_delete=models.CASCADE, related_name="chunks")
    page_number = models.PositiveIntegerField()
    chunk_index = models.PositiveIntegerField(help_text="Order of the chunk within the document.")
    text = models.TextField()
    embedding = VectorField(dimensions=settings.EMBEDDING_DIMENSIONS)
    # "provider:model:dimensions" - search ignores chunks made by another embedding setup.
    embedding_model = models.CharField(max_length=120)

    class Meta:
        ordering = ("document", "chunk_index")
        constraints = [
            models.UniqueConstraint(fields=("document", "chunk_index"), name="unique_document_chunk"),
        ]
        indexes = [
            HnswIndex(
                name="chunk_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
        ]

    def __str__(self):
        return f"{self.document} p.{self.page_number} #{self.chunk_index}"
