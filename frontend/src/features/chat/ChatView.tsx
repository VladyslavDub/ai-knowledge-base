import { useEffect, useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowUp, FileSearch, SearchX } from "lucide-react";
import { ApiError } from "../../api/client";
import { conversations } from "../../api/endpoints";
import { keys, useConversation } from "../../api/queries";
import type { ConversationDetail, KbDocument, Message } from "../../api/types";
import { LogoMark } from "../../components/Logo";
import { Alert, Button, Spinner } from "../../components/ui";
import { AnswerText } from "./AnswerText";
import { FeedbackControls } from "./FeedbackControls";

export const MAX_QUESTION_CHARS = 2000;

export interface ActiveSource {
  messageId: number;
  number: number;
}

export function ChatView({
  ws,
  conversationId,
  readyDocuments,
  documentsLoaded,
  activeSource,
  onOpenSource,
  toolbar,
}: {
  ws: number;
  conversationId: number | null;
  readyDocuments: KbDocument[];
  documentsLoaded: boolean;
  activeSource: ActiveSource | null;
  onOpenSource: (source: ActiveSource) => void;
  toolbar?: ReactNode;
}) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const conversation = useConversation(ws, conversationId);
  const [draft, setDraft] = useState("");
  const [pendingQuestion, setPendingQuestion] = useState<string | null>(null);
  const [askError, setAskError] = useState<Error | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    setAskError(null);
  }, [conversationId]);

  const ask = useMutation({
    mutationFn: async (question: string) => {
      let id = conversationId;
      let created = false;
      if (id === null) {
        id = (await conversations.create(ws)).id;
        created = true;
      }
      try {
        return { id, created, result: await conversations.ask(ws, id, question) };
      } catch (error) {
        // The server rolls the question back on AI errors; don't leave an empty conversation behind.
        if (created) void conversations.remove(ws, id).catch(() => undefined);
        throw error;
      }
    },
    onMutate: (question) => {
      setPendingQuestion(question);
      setAskError(null);
      setDraft("");
    },
    onSuccess: ({ id, created, result }) => {
      const appended = [result.question, result.answer];
      if (created) {
        const now = result.answer.created_at;
        queryClient.setQueryData<ConversationDetail>(keys.conversation(ws, id), {
          id,
          title: result.question.content.slice(0, 80),
          message_count: 2,
          created_at: now,
          updated_at: now,
          messages: appended,
        });
        navigate(`/w/${ws}/c/${id}`);
      } else {
        queryClient.setQueryData<ConversationDetail>(keys.conversation(ws, id), (detail) =>
          detail ? { ...detail, messages: [...detail.messages, ...appended] } : detail,
        );
      }
      void queryClient.invalidateQueries({ queryKey: keys.conversations(ws), exact: true });
    },
    onError: (error, question) => {
      setAskError(error);
      setDraft(question);
    },
    onSettled: () => setPendingQuestion(null),
  });

  const messages = conversation.data?.messages ?? [];
  const noDocuments = documentsLoaded && readyDocuments.length === 0;
  const trimmed = draft.trim();
  const tooLong = draft.length > MAX_QUESTION_CHARS;
  const canSend = trimmed.length > 0 && !tooLong && !ask.isPending && !noDocuments;

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ block: "end", behavior: "smooth" });
  }, [messages.length, pendingQuestion, askError]);

  // Grow the composer with its content, up to a limit set in CSS.
  useLayoutEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${el.scrollHeight}px`;
  }, [draft]);

  function send(question: string) {
    const text = question.trim();
    if (!text || ask.isPending || text.length > MAX_QUESTION_CHARS) return;
    ask.mutate(text);
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (canSend) send(draft);
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      if (canSend) send(draft);
    }
  }

  const isNew = conversationId === null;
  const title = isNew ? "New conversation" : conversation.data?.title || "New conversation";

  return (
    <section className="chat" aria-label="Chat">
      <header className="chat__bar">
        {toolbar}
        <h1 className="chat__title" title={title}>
          {title}
        </h1>
      </header>

      <div className="chat__scroll">
        <div className="chat__thread">
          {!isNew && conversation.isPending ? (
            <div className="chat__center">
              <Spinner label="Loading conversation" />
            </div>
          ) : !isNew && conversation.isError ? (
            <div className="chat__center">
              <Alert
                title={
                  conversation.error instanceof ApiError && conversation.error.status === 404
                    ? "This conversation doesn't exist anymore"
                    : "Couldn't load this conversation"
                }
                action={<Button size="sm" onClick={() => navigate(`/w/${ws}`)}>Start a new one</Button>}
              />
            </div>
          ) : messages.length === 0 && !pendingQuestion ? (
            <Welcome
              noDocuments={noDocuments}
              readyDocuments={readyDocuments}
              disabled={ask.isPending}
              onAsk={send}
            />
          ) : (
            <ol className="thread" aria-label="Messages">
              {messages.map((message) =>
                message.role === "user" ? (
                  <li key={message.id} className="msg msg--user">
                    <p className="msg__question">{message.content}</p>
                  </li>
                ) : (
                  <AssistantMessage
                    key={message.id}
                    ws={ws}
                    conversationId={conversationId!}
                    message={message}
                    activeNumber={activeSource?.messageId === message.id ? activeSource.number : null}
                    onCite={(number) => onOpenSource({ messageId: message.id, number })}
                  />
                ),
              )}
              {pendingQuestion && (
                <>
                  <li className="msg msg--user msg--pending">
                    <p className="msg__question">{pendingQuestion}</p>
                  </li>
                  <li className="msg msg--assistant">
                    <span className="msg__avatar" aria-hidden>
                      <LogoMark size={26} />
                    </span>
                    <div className="msg__body">
                      <p className="thinking" role="status">
                        <span className="thinking__dots" aria-hidden>
                          <i />
                          <i />
                          <i />
                        </span>
                        Searching your documents
                      </p>
                    </div>
                  </li>
                </>
              )}
            </ol>
          )}

          {askError && (
            <div className="chat__error">
              {askError instanceof ApiError && askError.isAiUnavailable ? (
                <Alert
                  tone="amber"
                  title="The AI assistant is temporarily unavailable"
                  action={<Button size="sm" onClick={() => send(draft)}>Try again</Button>}
                >
                  Your question wasn't saved. Wait a minute and send it again.
                </Alert>
              ) : (
                <Alert title="The question wasn't sent" action={<Button size="sm" onClick={() => send(draft)}>Try again</Button>}>
                  {askError.message}
                </Alert>
              )}
            </div>
          )}
          <div ref={endRef} />
        </div>
      </div>

      <form className="composer" onSubmit={onSubmit}>
        <div className={`composer__box ${tooLong ? "composer__box--invalid" : ""}`}>
          <label htmlFor="question" className="sr-only">
            Your question
          </label>
          <textarea
            id="question"
            ref={inputRef}
            className="composer__input"
            rows={1}
            placeholder={noDocuments ? "Upload a document to start asking questions" : "Ask a question about your documents"}
            value={draft}
            disabled={noDocuments}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={onKeyDown}
            aria-describedby="composer-hint"
            aria-invalid={tooLong || undefined}
          />
          <button type="submit" className="composer__send" disabled={!canSend} aria-label="Send question">
            {ask.isPending ? <Spinner label="Sending" /> : <ArrowUp size={18} />}
          </button>
        </div>
        <p id="composer-hint" className={`composer__hint ${tooLong ? "composer__hint--error" : ""}`}>
          {tooLong
            ? `${draft.length} / ${MAX_QUESTION_CHARS} characters. Shorten your question.`
            : "Enter to send, Shift + Enter for a new line. Answers use only this workspace's documents."}
        </p>
      </form>
    </section>
  );
}

function AssistantMessage({
  ws,
  conversationId,
  message,
  activeNumber,
  onCite,
}: {
  ws: number;
  conversationId: number;
  message: Message;
  activeNumber: number | null;
  onCite: (number: number) => void;
}) {
  return (
    <li className={`msg msg--assistant ${message.not_found ? "msg--not-found" : ""}`}>
      <span className="msg__avatar" aria-hidden>
        <LogoMark size={26} />
      </span>
      <div className="msg__body">
        {message.not_found ? (
          <div className="not-found-answer">
            <p className="not-found-answer__title">
              <SearchX size={17} aria-hidden /> Not found in your documents
            </p>
            <p>{message.content}</p>
          </div>
        ) : (
          <>
            <AnswerText content={message.content} citations={message.citations} activeNumber={activeNumber} onCite={onCite} />
            {message.citations.length > 0 && (
              <div className="sources">
                <p className="sources__label">Sources</p>
                <ul className="sources__list">
                  {message.citations.map((c) => (
                    <li key={c.number}>
                      <button
                        type="button"
                        className={`source-chip ${activeNumber === c.number ? "source-chip--active" : ""}`}
                        onClick={() => onCite(c.number)}
                      >
                        <span className="cite cite--static" aria-hidden>
                          {c.number}
                        </span>
                        <span className="source-chip__title">{c.document_title}</span>
                        {c.page_number && <span className="source-chip__page">p. {c.page_number}</span>}
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
        <FeedbackControls ws={ws} conversationId={conversationId} message={message} />
      </div>
    </li>
  );
}

function Welcome({
  noDocuments,
  readyDocuments,
  disabled,
  onAsk,
}: {
  noDocuments: boolean;
  readyDocuments: KbDocument[];
  disabled: boolean;
  onAsk: (question: string) => void;
}) {
  const suggestions = readyDocuments.slice(0, 3).map((d) => `What are the key points of "${d.title}"?`);
  return (
    <div className="welcome">
      <span className="welcome__icon" aria-hidden>
        <FileSearch size={26} />
      </span>
      <h2 className="welcome__title">{noDocuments ? "Add a document to get started" : "Ask your documents"}</h2>
      <p className="welcome__text">
        {noDocuments
          ? "Upload a PDF or TXT file in the Documents panel. Once it's ready, ask anything it covers."
          : "Answers come only from this workspace's documents, with a link to the exact page. If the documents don't cover a question, the assistant says so."}
      </p>
      {suggestions.length > 0 && (
        <ul className="welcome__suggestions" aria-label="Suggested questions">
          {suggestions.map((s) => (
            <li key={s}>
              <button type="button" className="suggestion" disabled={disabled} onClick={() => onAsk(s)}>
                {s}
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
