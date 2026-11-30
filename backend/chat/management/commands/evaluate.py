"""Run a set of known questions against a workspace and report answer quality.

Each case is {"question", "sources": [[document title, page], ...]} (the answer must cite at
least one of these pages) or {"question", "not_found": true} (the assistant must decline).

In --search-only mode a "not_found" case passes only if the similarity threshold alone rejects it;
in full mode the LLM's NOT_FOUND check is the second line of defence.

    python manage.py evaluate --workspace 2
    python manage.py evaluate --workspace 2 --search-only   # retrieval + threshold, no LLM calls
"""

import json
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from ai.providers import ProviderError
from chat.services import generate_answer
from documents.vectors import search
from workspaces.models import Workspace

DEFAULT_FILE = Path(__file__).resolve().parents[2] / "eval" / "acme_questions.json"


class Command(BaseCommand):
    help = "Evaluate answers on a set of known questions (accuracy of citations and of 'not found')."

    def add_arguments(self, parser):
        parser.add_argument("--workspace", type=int, required=True)
        parser.add_argument("--file", default=str(DEFAULT_FILE))
        parser.add_argument("--search-only", action="store_true", help="Check retrieval only (no LLM quota used).")
        parser.add_argument("--delay", type=float, default=0.0, help="Seconds between questions (free-tier limits).")

    def handle(self, *args, workspace, file, search_only, delay, **options):
        try:
            space = Workspace.objects.get(pk=workspace)
        except Workspace.DoesNotExist as exc:
            raise CommandError(f"Workspace {workspace} does not exist") from exc
        cases = json.loads(Path(file).read_text(encoding="utf-8"))

        passed = 0
        self.stdout.write(f"Threshold SEARCH_MIN_SCORE = {settings.SEARCH_MIN_SCORE}\n")
        for i, case in enumerate(cases):
            if i and delay:
                time.sleep(delay)
            try:
                ok, detail = (self._check_search if search_only else self._check_answer)(space, case)
                mark = self.style.SUCCESS("PASS") if ok else self.style.ERROR("FAIL")
            except ProviderError as exc:
                ok, detail, mark = False, str(exc), self.style.WARNING("ERROR")
            passed += ok
            self.stdout.write(f"{mark}  {case['question']}\n      {detail}")

        summary = f"\n{passed}/{len(cases)} passed"
        self.stdout.write(self.style.SUCCESS(summary) if passed == len(cases) else self.style.WARNING(summary))

    def _check_search(self, space, case):
        hits = search(space, case["question"], top_k=1)
        top = hits[0] if hits else None
        score = top.score if top else 0.0
        found = score >= settings.SEARCH_MIN_SCORE
        if case.get("not_found"):
            return not found, f"top score {score:.3f} (must be below threshold)"
        right_page = top and (top.chunk.document.title, top.chunk.page_number) in _expected(case)
        where = f"{top.chunk.document.title} p.{top.chunk.page_number}" if top else "nothing"
        return bool(found and right_page), f"top: {where}, score {score:.3f}"

    def _check_answer(self, space, case):
        result = generate_answer(space, case["question"])
        score = f"top score {result.top_score:.3f}" if result.top_score is not None else "no chunks"
        if case.get("not_found"):
            return result.not_found, f"{'declined' if result.not_found else 'ANSWERED: ' + result.text[:90]} ({score})"
        cited = {(hit.chunk.document.title, hit.chunk.page_number) for _, hit in result.sources}
        ok = not result.not_found and bool(cited & _expected(case))
        pages = ", ".join(f"{title} p.{page}" for title, page in sorted(cited)) or "none"
        return ok, f"cited: {pages} ({score}) -> {result.text[:90]!r}"


def _expected(case):
    return {(title, page) for title, page in case["sources"]}
