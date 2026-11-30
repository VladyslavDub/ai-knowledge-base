import logging

from celery import shared_task
from django.core.exceptions import ImproperlyConfigured
from django.db import transaction
from django.utils import timezone

from ai.providers import ProviderError

from .extraction import ExtractionError, extract_pages
from .models import Document, DocumentChunk, DocumentPage
from .vectors import build_chunks

logger = logging.getLogger(__name__)


@shared_task(name="documents.process_document")
def process_document(document_id):
    """Extract page texts, chunk and embed them, then mark the document ready or failed."""
    updated = Document.objects.filter(pk=document_id, status=Document.Status.PENDING).update(
        status=Document.Status.PROCESSING, error="", updated_at=timezone.now()
    )
    if not updated:
        # Deleted meanwhile, or already picked up by another run.
        return

    document = Document.objects.get(pk=document_id)
    try:
        pages = extract_pages(document)
        chunks = build_chunks(document, pages)
    except ExtractionError as exc:
        _fail(document, str(exc))
        return
    except ImproperlyConfigured:
        _fail(document, "The AI provider is not configured on the server, so the document can't be indexed.")
        return
    except ProviderError as exc:
        _fail(document, f"Indexing failed: {exc}")
        return
    except Exception:
        # Log the id only: document content must not end up in logs.
        logger.exception("Unexpected error while processing document %s", document_id)
        _fail(document, "Processing failed because of an internal error. Try again later.")
        return

    with transaction.atomic():
        DocumentPage.objects.filter(document=document).delete()
        DocumentChunk.objects.filter(document=document).delete()
        DocumentPage.objects.bulk_create(
            DocumentPage(document=document, page_number=number, text=text)
            for number, text in enumerate(pages, start=1)
        )
        DocumentChunk.objects.bulk_create(chunks)
        Document.objects.filter(pk=document.pk).update(
            status=Document.Status.READY,
            page_count=len(pages),
            error="",
            processed_at=timezone.now(),
            updated_at=timezone.now(),
        )


def _fail(document, message):
    Document.objects.filter(pk=document.pk).update(
        status=Document.Status.FAILED, error=message, processed_at=timezone.now(), updated_at=timezone.now()
    )


def enqueue_processing(document):
    """Queue processing once the surrounding transaction has committed."""
    transaction.on_commit(lambda: process_document.delay(document.pk))
