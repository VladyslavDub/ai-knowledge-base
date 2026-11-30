"""Answer a question from the workspace's documents (retrieve, then generate with citations)."""

from dataclasses import dataclass, field

from django.conf import settings
from django.db import transaction

from ai.providers import ChatMessage, get_llm_provider
from documents.vectors import SearchHit, search

from .models import Citation, Conversation, Message
from .prompts import NOT_FOUND_ANSWER, parse_answer, system_prompt, user_prompt


@dataclass
class AnswerResult:
    text: str
    not_found: bool
    model: str = ""
    sources: list[tuple[int, SearchHit]] = field(default_factory=list)  # (citation number, hit)
    top_score: float | None = None


def retrieve(workspace, question, previous_question=None):
    """Search with the question; for follow-ups ("and what if...?") also with the previous question
    prepended, keeping each chunk's best score. Follow-ups alone often lack the subject."""
    top_k = settings.CHAT_CONTEXT_CHUNKS
    best = {hit.chunk.id: hit for hit in search(workspace, question, top_k=top_k)}
    if previous_question:
        for hit in search(workspace, f"{previous_question}\n{question}", top_k=top_k):
            if hit.chunk.id not in best or hit.score > best[hit.chunk.id].score:
                best[hit.chunk.id] = hit
    return sorted(best.values(), key=lambda hit: hit.score, reverse=True)[:top_k]


def generate_answer(workspace, question, history=()):
    """Pure RAG step: no database writes. `history` is a list of ChatMessage (oldest first)."""
    previous_question = next((m.content for m in reversed(history) if m.role == "user"), None)
    hits = retrieve(workspace, question, previous_question)
    top_score = hits[0].score if hits else None
    evidence = [hit for hit in hits if hit.score >= settings.SEARCH_MIN_SCORE]
    if not evidence:
        # Weak or no context: answer honestly without asking the model to improvise.
        return AnswerResult(text=NOT_FOUND_ANSWER, not_found=True, top_score=top_score)

    llm = get_llm_provider()
    response = llm.generate(
        system_prompt(workspace.name),
        [*history, ChatMessage(role="user", content=user_prompt(question, evidence))],
    )
    parsed = parse_answer(response.text, len(evidence))
    if parsed.not_found:
        # Also covers answers without any valid citation: an uncited claim can't be verified.
        return AnswerResult(text=NOT_FOUND_ANSWER, not_found=True, model=response.model, top_score=top_score)
    return AnswerResult(
        text=parsed.text,
        not_found=False,
        model=response.model,
        sources=[(number, evidence[number - 1]) for number in parsed.numbers],
        top_score=top_score,
    )


def _history(conversation, before_id):
    recent = conversation.messages.filter(id__lt=before_id).order_by("-created_at", "-id")
    recent = list(recent[: settings.CHAT_HISTORY_MESSAGES])[::-1]
    return [ChatMessage(role=m.role, content=m.content) for m in recent]


def ask(conversation: Conversation, question: str):
    """Store the question and the answer. On AI errors nothing is kept, so the user can simply retry."""
    question = question.strip()
    with transaction.atomic():
        question_message = Message.objects.create(
            conversation=conversation, role=Message.Role.USER, content=question
        )
        if not conversation.title:
            conversation.title = question[:80] + ("…" if len(question) > 80 else "")
        conversation.save(update_fields=["title", "updated_at"])

    try:
        result = generate_answer(conversation.workspace, question, _history(conversation, question_message.id))
    except Exception:
        question_message.delete()
        raise

    with transaction.atomic():
        answer = Message.objects.create(
            conversation=conversation,
            role=Message.Role.ASSISTANT,
            content=result.text,
            not_found=result.not_found,
            model=result.model,
        )
        Citation.objects.bulk_create(
            Citation(
                message=answer,
                number=number,
                chunk=hit.chunk,
                document=hit.chunk.document,
                document_title=hit.chunk.document.title,
                page_number=hit.chunk.page_number,
                text=hit.chunk.text,
                score=hit.score,
            )
            for number, hit in result.sources
        )
    return question_message, answer
