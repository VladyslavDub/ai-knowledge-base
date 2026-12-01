"""Create the public demo: a demo account and sample workspaces with indexed documents.

    python manage.py seed_demo                 # safe to run on every deploy
    python manage.py seed_demo --reset         # delete the demo workspaces and build them again

The workspaces belong to a service account; the demo user is a regular member, so visitors can
read, upload and chat, but can't delete or rename the sample documents or the workspaces.
Documents that are already ready are skipped, so re-running costs no embedding quota.
"""

import os

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction

from core.demo.content import WORKSPACES
from core.demo.pdf import render_pdf
from documents.models import Document
from documents.tasks import process_document
from users.models import User
from workspaces.models import Membership, Workspace

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "knowledge-hub-demo"
OWNER_EMAIL = "content@knowledge-hub.example"


class Command(BaseCommand):
    help = "Create the demo account and sample workspaces with indexed documents (idempotent)."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Delete the demo workspaces first.")

    def handle(self, *args, reset, **options):
        demo = self._demo_user()
        owner = self._owner()

        if reset:
            deleted, _ = Workspace.objects.filter(owner=owner).delete()
            self.stdout.write(f"Deleted the demo workspaces ({deleted} rows).")

        for spec in WORKSPACES:
            workspace = self._workspace(spec, owner, demo)
            for doc_spec in spec["documents"]:
                self._document(workspace, owner, doc_spec)

        self.stdout.write(self.style.SUCCESS(f"Demo ready. Log in as {DEMO_EMAIL}."))

    def _demo_user(self):
        password = os.environ.get("DEMO_PASSWORD") or DEMO_PASSWORD
        user, created = User.objects.get_or_create(
            email=DEMO_EMAIL, defaults={"first_name": "Demo", "last_name": "User"}
        )
        # The password is reset on every run, so a visitor can't lock others out of the demo.
        user.set_password(password)
        user.is_active = True
        user.save()
        self.stdout.write(f"{'Created' if created else 'Updated'} the demo user {DEMO_EMAIL}.")
        return user

    def _owner(self):
        owner, created = User.objects.get_or_create(
            email=OWNER_EMAIL, defaults={"first_name": "Knowledge", "last_name": "Hub"}
        )
        if created:
            owner.set_unusable_password()  # a content owner only, nobody logs in with it
            owner.save()
        return owner

    @transaction.atomic
    def _workspace(self, spec, owner, demo):
        workspace, created = Workspace.objects.get_or_create(
            owner=owner, name=spec["name"], defaults={"description": spec["description"]}
        )
        if not created and workspace.description != spec["description"]:
            workspace.description = spec["description"]
            workspace.save(update_fields=["description", "updated_at"])
        Membership.objects.get_or_create(workspace=workspace, user=owner, defaults={"role": Membership.Role.OWNER})
        Membership.objects.get_or_create(workspace=workspace, user=demo, defaults={"role": Membership.Role.MEMBER})
        self.stdout.write(f"Workspace \"{workspace.name}\" (id {workspace.id}) {'created' if created else 'exists'}.")
        return workspace

    def _document(self, workspace, owner, spec):
        title = spec["title"]
        document = Document.objects.filter(workspace=workspace, title=title).first()
        if document and document.status == Document.Status.READY:
            self.stdout.write(f"  {title}: ready, skipped")
            return

        if document is None:
            if "pages" in spec:
                content, file_type = render_pdf(spec["pages"], title=title), Document.FileType.PDF
            else:
                content, file_type = spec["text"].encode("utf-8"), Document.FileType.TXT
            document = Document(
                workspace=workspace,
                title=title,
                file_type=file_type,
                size_bytes=len(content),
                uploaded_by=owner,
            )
            document.file.save(f"{title}", ContentFile(content), save=False)
            document.save()
        else:
            Document.objects.filter(pk=document.pk).update(status=Document.Status.PENDING, error="")

        # Processed here, not queued: the command finishes with every document searchable.
        process_document(document.pk)
        document.refresh_from_db()
        if document.status == Document.Status.READY:
            self.stdout.write(f"  {title}: indexed ({document.page_count} page{"s" if document.page_count != 1 else ""})")
        else:
            self.stdout.write(self.style.WARNING(f"  {title}: {document.status}, {document.error}"))
