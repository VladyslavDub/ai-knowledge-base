from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from conftest import build_pdf
from documents.models import Document
from documents.tasks import process_document

pytestmark = pytest.mark.django_db


def url(workspace, document=None, suffix=""):
    base = f"/api/workspaces/{workspace.id}/documents/"
    return f"{base}{document.id}/{suffix}" if document else base


def pdf_file(name="Returns.pdf", pages=("Returns are accepted within 30 days.", "Refunds take 5 days.")):
    return SimpleUploadedFile(name, build_pdf(list(pages)), content_type="application/pdf")


def txt_file(name="faq.txt", content="Shipping is free over $50.".encode()):
    return SimpleUploadedFile(name, content, content_type="text/plain")


@pytest.fixture
def upload(client_for, django_capture_on_commit_callbacks):
    """Upload as `user` and run the queued processing task, like the worker would."""

    def do(user, workspace, file, **data):
        with django_capture_on_commit_callbacks(execute=True):
            return client_for(user).post(url(workspace), {"file": file, **data}, format="multipart")

    return do


# ---------- Upload and processing ----------


def test_pdf_upload_is_processed_into_pages(alice, make_workspace, upload):
    workspace = make_workspace(alice)

    response = upload(alice, workspace, pdf_file())

    assert response.status_code == 201
    assert response.data["title"] == "Returns.pdf"
    assert response.data["file_type"] == "pdf"
    assert response.data["status"] == "pending"  # processing happens in the background
    document = Document.objects.get(pk=response.data["id"])
    assert document.status == Document.Status.READY
    assert document.page_count == 2
    assert [page.text for page in document.pages.all()] == [
        "Returns are accepted within 30 days.",
        "Refunds take 5 days.",
    ]
    assert document.uploaded_by == alice
    # Stored under a random name, not the user's filename.
    assert "Returns" not in document.file.name


def test_txt_upload_is_processed_as_one_page(alice, make_workspace, upload):
    workspace = make_workspace(alice)

    response = upload(alice, workspace, txt_file(), title="Shipping FAQ")

    document = Document.objects.get(pk=response.data["id"])
    assert document.title == "Shipping FAQ"
    assert document.status == Document.Status.READY
    assert document.pages.get().text == "Shipping is free over $50."


@pytest.mark.parametrize(
    ("file", "message"),
    [
        (SimpleUploadedFile("fake.pdf", b"just text pretending", content_type="application/pdf"), "not a valid PDF"),
        (SimpleUploadedFile("report.docx", b"PK\x03\x04...", content_type="application/msword"), "Only PDF and TXT"),
        (SimpleUploadedFile("latin1.txt", "café".encode("latin-1")), "UTF-8"),
        (SimpleUploadedFile("binary.txt", b"abc\x00def"), "not a plain text"),
        (SimpleUploadedFile("empty.txt", b""), "empty"),
    ],
)
def test_invalid_files_are_rejected(alice, make_workspace, upload, file, message):
    workspace = make_workspace(alice)

    response = upload(alice, workspace, file)

    assert response.status_code == 400
    assert message in str(response.data["file"])
    assert not Document.objects.exists()


def test_too_large_file_is_rejected(alice, make_workspace, upload, settings):
    settings.MAX_UPLOAD_MB = 0
    settings.MAX_UPLOAD_BYTES = 10
    workspace = make_workspace(alice)

    response = upload(alice, workspace, txt_file(content=b"x" * 11))

    assert response.status_code == 400
    assert not Document.objects.exists()


def test_damaged_pdf_fails_with_reason(alice, make_workspace, upload):
    workspace = make_workspace(alice)
    broken = SimpleUploadedFile("broken.pdf", b"%PDF-1.4\nthis is not really a pdf")

    response = upload(alice, workspace, broken)

    document = Document.objects.get(pk=response.data["id"])
    assert document.status == Document.Status.FAILED
    assert document.error
    assert not document.pages.exists()


def test_pdf_without_text_fails_with_reason(alice, make_workspace, upload):
    workspace = make_workspace(alice)

    response = upload(alice, workspace, pdf_file(pages=("",)))

    document = Document.objects.get(pk=response.data["id"])
    assert document.status == Document.Status.FAILED
    assert "No text found" in document.error


def test_unexpected_error_marks_document_failed(alice, make_workspace, upload, monkeypatch):
    def explode(document):
        raise RuntimeError("boom")

    monkeypatch.setattr("documents.tasks.extract_pages", explode)
    workspace = make_workspace(alice)

    response = upload(alice, workspace, txt_file())

    document = Document.objects.get(pk=response.data["id"])
    assert document.status == Document.Status.FAILED
    assert "internal error" in document.error
    assert "boom" not in document.error


def test_too_many_pdf_pages_fails(alice, make_workspace, upload, settings):
    settings.MAX_PDF_PAGES = 1
    workspace = make_workspace(alice)

    response = upload(alice, workspace, pdf_file())

    document = Document.objects.get(pk=response.data["id"])
    assert document.status == Document.Status.FAILED
    assert "limit is 1" in document.error


def test_reprocess_runs_processing_again(
    alice, make_workspace, upload, client_for, monkeypatch, django_capture_on_commit_callbacks
):
    def explode(document):
        raise RuntimeError("temporary outage")

    workspace = make_workspace(alice)
    with monkeypatch.context() as patched:
        patched.setattr("documents.tasks.extract_pages", explode)
        document = Document.objects.get(pk=upload(alice, workspace, txt_file()).data["id"])
    assert document.status == Document.Status.FAILED

    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(alice).post(url(workspace, document, "reprocess/"))

    assert response.status_code == 202
    document.refresh_from_db()
    assert document.status == Document.Status.READY
    assert document.error == ""


def test_reprocess_is_refused_while_busy(alice, make_workspace, client_for):
    workspace = make_workspace(alice)
    document = Document.objects.create(
        workspace=workspace, title="a.txt", file="x.txt", file_type="txt", size_bytes=1, uploaded_by=alice
    )

    assert client_for(alice).post(url(workspace, document, "reprocess/")).status_code == 400


def test_title_can_be_renamed(alice, make_workspace, upload, client_for):
    workspace = make_workspace(alice)
    document = Document.objects.get(pk=upload(alice, workspace, txt_file()).data["id"])

    response = client_for(alice).patch(url(workspace, document), {"title": "  Shipping  "}, format="json")

    assert response.status_code == 200
    assert response.data["title"] == "Shipping"
    assert response.data["status"] == "ready"


# ---------- Isolation between workspaces ----------


def test_anonymous_user_cannot_list_documents(alice, make_workspace, client_for):
    assert client_for().get(url(make_workspace(alice))).status_code == 401


def test_outsider_cannot_list_or_upload(alice, bob, make_workspace, upload, client_for):
    workspace = make_workspace(alice)
    upload(alice, workspace, txt_file())

    assert client_for(bob).get(url(workspace)).status_code == 404
    assert upload(bob, workspace, txt_file("evil.txt")).status_code == 404
    assert Document.objects.count() == 1


def test_outsider_cannot_read_change_or_delete_document(alice, bob, make_workspace, upload, client_for):
    workspace = make_workspace(alice)
    document = Document.objects.get(pk=upload(alice, workspace, txt_file()).data["id"])
    client = client_for(bob)

    assert client.get(url(workspace, document)).status_code == 404
    assert client.patch(url(workspace, document), {"title": "x"}, format="json").status_code == 404
    assert client.post(url(workspace, document, "reprocess/")).status_code == 404
    assert client.delete(url(workspace, document)).status_code == 404
    assert Document.objects.filter(pk=document.pk).exists()


def test_document_is_not_reachable_through_another_workspace(alice, bob, make_workspace, upload, client_for):
    alice_space = make_workspace(alice, "Alice")
    bob_space = make_workspace(bob, "Bob")
    document = Document.objects.get(pk=upload(alice, alice_space, txt_file()).data["id"])

    # Bob uses his own workspace id with Alice's document id.
    assert client_for(bob).get(url(bob_space, document)).status_code == 404
    assert client_for(bob).get(url(bob_space)).data["count"] == 0


# ---------- Members vs owner ----------


def test_member_can_list_and_upload(alice, bob, make_workspace, upload, client_for):
    workspace = make_workspace(alice, members=[bob])
    upload(alice, workspace, txt_file())

    assert upload(bob, workspace, txt_file("bob.txt")).status_code == 201
    assert client_for(bob).get(url(workspace)).data["count"] == 2


def test_member_cannot_delete_someone_elses_document(alice, bob, make_workspace, upload, client_for):
    workspace = make_workspace(alice, members=[bob])
    document = Document.objects.get(pk=upload(alice, workspace, txt_file()).data["id"])

    assert client_for(bob).delete(url(workspace, document)).status_code == 403
    assert Document.objects.filter(pk=document.pk).exists()


def test_uploader_and_owner_can_delete_and_file_is_removed(
    alice, bob, make_workspace, upload, client_for, django_capture_on_commit_callbacks
):
    workspace = make_workspace(alice, members=[bob])
    own = Document.objects.get(pk=upload(bob, workspace, txt_file("bob.txt")).data["id"])
    other = Document.objects.get(pk=upload(bob, workspace, txt_file("bob2.txt")).data["id"])
    storage, own_name = own.file.storage, own.file.name
    assert storage.exists(own_name)

    with django_capture_on_commit_callbacks(execute=True):
        assert client_for(bob).delete(url(workspace, own)).status_code == 204
        assert client_for(alice).delete(url(workspace, other)).status_code == 204

    assert not Document.objects.exists()
    assert not storage.exists(own_name)


# ---------- Processing modes and stale runs ----------


def test_thread_mode_processes_in_a_background_thread(
    alice, make_workspace, client_for, settings, monkeypatch, django_capture_on_commit_callbacks
):
    settings.DOCUMENT_PROCESSING = "thread"
    started = []

    class InlineThread:
        """Runs the target when started, so the test can check the outcome without real threads."""

        def __init__(self, target, args, daemon, name):
            started.append({"daemon": daemon, "name": name})
            self.target, self.args = target, args

        def start(self):
            self.target(*self.args)

    monkeypatch.setattr("documents.tasks.threading.Thread", InlineThread)
    monkeypatch.setattr("documents.tasks.connection.close", lambda: None)  # keep the test's connection
    workspace = make_workspace(alice)

    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(alice).post(url(workspace), {"file": txt_file()}, format="multipart")

    assert response.status_code == 201
    assert response.data["status"] == "pending"  # the request doesn't wait for processing
    assert started == [{"daemon": True, "name": f"document-{response.data['id']}"}]
    assert Document.objects.get(pk=response.data["id"]).status == Document.Status.READY


def test_unknown_processing_mode_is_rejected(monkeypatch):
    import importlib

    import config.settings as project_settings

    monkeypatch.setenv("DOCUMENT_PROCESSING", "cron")
    with pytest.raises(RuntimeError, match="DOCUMENT_PROCESSING"):
        importlib.reload(project_settings)
    monkeypatch.delenv("DOCUMENT_PROCESSING")
    importlib.reload(project_settings)


def test_a_stale_run_can_be_processed_again(alice, make_workspace, client_for, settings, django_capture_on_commit_callbacks):
    settings.DOCUMENT_STALE_AFTER_SECONDS = 60
    workspace = make_workspace(alice)
    document = Document.objects.create(
        workspace=workspace, title="a.txt", file_type="txt", size_bytes=4, uploaded_by=alice,
        status=Document.Status.PROCESSING,
    )
    document.file.save("a.txt", SimpleUploadedFile("a.txt", b"Text"), save=True)
    # As if the server restarted ten minutes ago in the middle of processing.
    Document.objects.filter(pk=document.pk).update(updated_at=document.updated_at - timedelta(minutes=10))

    listed = client_for(alice).get(url(workspace)).data["results"][0]
    assert listed["status"] == "processing" and listed["is_busy"] is False

    with django_capture_on_commit_callbacks(execute=True):
        response = client_for(alice).post(url(workspace, document, "reprocess/"))

    assert response.status_code == 202
    document.refresh_from_db()
    assert document.status == Document.Status.READY


def test_reprocess_uses_saved_text_when_the_file_is_gone(
    alice, make_workspace, upload, client_for, django_capture_on_commit_callbacks
):
    workspace = make_workspace(alice)
    document = Document.objects.get(pk=upload(alice, workspace, pdf_file()).data["id"])
    document.file.delete(save=False)  # as after a restart on a temporary disk

    with django_capture_on_commit_callbacks(execute=True):
        assert client_for(alice).post(url(workspace, document, "reprocess/")).status_code == 202

    document.refresh_from_db()
    assert document.status == Document.Status.READY
    assert list(document.pages.values_list("page_number", "text")) == [
        (1, "Returns are accepted within 30 days."),
        (2, "Refunds take 5 days."),
    ]
    assert document.chunks.count() == 2


def test_missing_file_without_saved_text_fails_with_a_clear_reason(alice, make_workspace, client_for, upload):
    workspace = make_workspace(alice)
    document = Document.objects.create(
        workspace=workspace, title="gone.txt", file="workspaces/x/gone.txt", file_type="txt", size_bytes=4,
        uploaded_by=alice,
    )

    process_document(document.pk)

    document.refresh_from_db()
    assert document.status == Document.Status.FAILED
    assert document.error == "The original file is no longer stored. Upload it again."
