from django.core.management.base import BaseCommand
from django.db import transaction

from documents.models import Document
from documents.tasks import enqueue_processing, process_document


class Command(BaseCommand):
    help = (
        "Re-process and re-embed documents. Run it after changing EMBEDDING_PROVIDER, "
        "EMBEDDING_MODEL or EMBEDDING_DIMENSIONS, or to retry failed documents."
    )

    def add_arguments(self, parser):
        parser.add_argument("--workspace", type=int, help="Only documents of this workspace id.")
        parser.add_argument("--failed-only", action="store_true", help="Only documents that failed.")
        parser.add_argument("--sync", action="store_true", help="Process here instead of queueing for the worker.")

    def handle(self, *args, workspace=None, failed_only=False, sync=False, **options):
        documents = Document.objects.exclude(status=Document.Status.PROCESSING)
        if workspace:
            documents = documents.filter(workspace_id=workspace)
        if failed_only:
            documents = documents.filter(status=Document.Status.FAILED)

        ids = list(documents.values_list("id", flat=True))
        Document.objects.filter(pk__in=ids).update(status=Document.Status.PENDING, error="")

        for document_id in ids:
            if sync:
                process_document(document_id)
            else:
                with transaction.atomic():
                    enqueue_processing(Document(pk=document_id))

        ready = Document.objects.filter(pk__in=ids, status=Document.Status.READY).count() if sync else None
        summary = f"{len(ids)} document(s) " + (f"processed, {ready} ready." if sync else "queued.")
        self.stdout.write(self.style.SUCCESS(summary))
