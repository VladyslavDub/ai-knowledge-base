import io
import json
from pathlib import Path

import pytest
from django.core.management import call_command
from pypdf import PdfReader

from core.demo.content import ACME_HANDBOOK, WORKSPACES
from core.demo.pdf import render_pdf
from core.management.commands.seed_demo import DEMO_EMAIL, DEMO_PASSWORD
from documents.extraction import normalize_text
from documents.models import Document
from users.models import User
from workspaces.models import Membership, Workspace

pytestmark = pytest.mark.django_db

EVAL_FILE = Path(__file__).resolve().parents[1] / "chat" / "eval" / "acme_questions.json"


def seed(*args):
    out = io.StringIO()
    call_command("seed_demo", *args, stdout=out)
    return out.getvalue()


def test_pdf_writer_keeps_one_text_layer_per_page():
    reader = PdfReader(io.BytesIO(render_pdf(ACME_HANDBOOK, title="Handbook")))

    assert len(reader.pages) == len(ACME_HANDBOOK)
    for page, source in zip(reader.pages, ACME_HANDBOOK):
        extracted = " ".join(normalize_text(page.extract_text()).split())
        assert extracted == " ".join(source.split())


def test_seed_creates_demo_account_workspaces_and_ready_documents():
    seed()

    demo = User.objects.get(email=DEMO_EMAIL)
    assert demo.check_password(DEMO_PASSWORD)
    for spec in WORKSPACES:
        workspace = Workspace.objects.get(name=spec["name"], members=demo)
        documents = Document.objects.filter(workspace=workspace)
        assert sorted(documents.values_list("title", flat=True)) == sorted(d["title"] for d in spec["documents"])
        assert set(documents.values_list("status", flat=True)) == {Document.Status.READY}
        assert all(d.chunks.exists() for d in documents)


def test_seed_is_idempotent_and_skips_ready_documents():
    seed()
    output = seed()

    assert "ready, skipped" in output
    assert Workspace.objects.filter(name="Acme Support").count() == 1
    assert Document.objects.count() == sum(len(spec["documents"]) for spec in WORKSPACES)


def test_seed_restores_the_demo_password(monkeypatch):
    seed()
    demo = User.objects.get(email=DEMO_EMAIL)
    demo.set_password("changed-by-a-visitor")
    demo.save()

    seed()

    demo.refresh_from_db()
    assert demo.check_password(DEMO_PASSWORD)


def test_reset_rebuilds_the_demo_workspaces():
    seed()
    old_ids = set(Workspace.objects.values_list("id", flat=True))

    seed("--reset")

    assert old_ids.isdisjoint(Workspace.objects.values_list("id", flat=True))
    assert Workspace.objects.count() == len(WORKSPACES)


def test_demo_user_can_use_but_not_destroy_the_sample_content(client_for):
    seed()
    demo = User.objects.get(email=DEMO_EMAIL)
    workspace = Workspace.objects.get(name="Acme Support")
    document = Document.objects.filter(workspace=workspace).first()
    client = client_for(demo)
    base = f"/api/workspaces/{workspace.id}/"

    assert Membership.objects.get(workspace=workspace, user=demo).role == Membership.Role.MEMBER
    assert client.get(f"{base}documents/").data["count"] == 3
    assert client.post(f"{base}search/", {"query": "express delivery"}, format="json").status_code == 200
    assert client.delete(f"{base}documents/{document.id}/").status_code == 403
    assert client.patch(f"{base}documents/{document.id}/", {"title": "x"}, format="json").status_code == 403
    assert client.delete(base).status_code in (403, 404)
    assert Document.objects.filter(pk=document.pk).exists()


def test_evaluation_questions_point_to_pages_of_the_demo_documents():
    """Keeps chat/eval/acme_questions.json in sync with the demo content."""
    acme = next(spec for spec in WORKSPACES if spec["name"] == "Acme Support")
    page_counts = {d["title"]: len(d.get("pages", [None])) for d in acme["documents"]}

    for case in json.loads(EVAL_FILE.read_text(encoding="utf-8")):
        for title, page in case.get("sources", []):
            assert title in page_counts, case["question"]
            assert 1 <= page <= page_counts[title], case["question"]
