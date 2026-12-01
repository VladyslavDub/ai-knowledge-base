import logging
import threading

from celery import shared_task
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import connection, transaction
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
        pages = _read_pages(document)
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


def _read_pages(document):
    """Page texts from the stored file, or from the saved pages if the file is gone.

    Hosting with a temporary disk (e.g. Render's free plan) loses uploads on restart; the text
    extracted earlier is still in the database, so the document can be re-indexed from it.
    """
    try:
        return extract_pages(document)
    except FileNotFoundError:
        saved = list(document.pages.order_by("page_number").values_list("text", flat=True))
        if not saved:
            raise ExtractionError("The original file is no longer stored. Upload it again.") from None
        logger.info("File of document %s is missing; re-indexing from saved page text", document.pk)
        return saved


def _fail(document, message):
    Document.objects.filter(pk=document.pk).update(
        status=Document.Status.FAILED, error=message, processed_at=timezone.now(), updated_at=timezone.now()
    )


def enqueue_processing(document):
    """Start processing once the surrounding transaction has committed.

    DOCUMENT_PROCESSING="celery" (default) queues a Celery task. "thread" runs it in a background
    thread of the web process: for free hosting without a worker or Redis. The request still
    returns at once and the UI polls the status as usual.
    """
    if settings.DOCUMENT_PROCESSING == "thread":
        transaction.on_commit(lambda: _start_thread(document.pk))
    else:
        transaction.on_commit(lambda: process_document.delay(document.pk))


def _start_thread(document_id):
    threading.Thread(target=_process_in_thread, args=(document_id,), daemon=True, name=f"document-{document_id}").start()


def _process_in_thread(document_id):
    try:
        process_document(document_id)
    except Exception:
        logger.exception("Background processing of document %s crashed", document_id)
    finally:
        # The thread opened its own database connection; don't leave it to the server to time out.
        connection.close()
