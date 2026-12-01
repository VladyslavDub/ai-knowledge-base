import { useState, type FormEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ThumbsDown, ThumbsUp } from "lucide-react";
import { conversations } from "../../api/endpoints";
import { keys } from "../../api/queries";
import type { ConversationDetail, Message, Rating } from "../../api/types";
import { Button } from "../../components/ui";

export function FeedbackControls({ ws, conversationId, message }: { ws: number; conversationId: number; message: Message }) {
  const queryClient = useQueryClient();
  const saved = message.feedback;
  const [commentOpen, setCommentOpen] = useState(false);
  const [comment, setComment] = useState(saved?.comment ?? "");
  const [pendingRating, setPendingRating] = useState<Rating | null>(null);

  const save = useMutation({
    mutationFn: (vars: { rating: Rating; comment: string }) =>
      conversations.feedback(ws, conversationId, message.id, vars.rating, vars.comment),
    onSuccess: (feedback) => {
      queryClient.setQueryData<ConversationDetail>(keys.conversation(ws, conversationId), (detail) =>
        detail && {
          ...detail,
          messages: detail.messages.map((m) => (m.id === message.id ? { ...m, feedback } : m)),
        },
      );
    },
  });

  const rating = pendingRating ?? saved?.rating ?? null;

  function rate(value: Rating) {
    setPendingRating(value);
    save.mutate(
      { rating: value, comment: saved?.comment ?? "" },
      { onSettled: () => setPendingRating(null) },
    );
    if (value === "down" && !saved?.comment) setCommentOpen(true);
  }

  function submitComment(event: FormEvent) {
    event.preventDefault();
    if (!rating) return;
    save.mutate({ rating, comment: comment.trim() }, { onSuccess: () => setCommentOpen(false) });
  }

  return (
    <div className="feedback">
      <div className="feedback__row">
        <span className="feedback__label" id={`fb-${message.id}`}>
          {saved ? "Thanks for the feedback" : "Was this helpful?"}
        </span>
        <div className="feedback__buttons" role="group" aria-labelledby={`fb-${message.id}`}>
          <button
            type="button"
            className={`fb-btn ${rating === "up" ? "fb-btn--on" : ""}`}
            aria-pressed={rating === "up"}
            aria-label="Helpful"
            title="Helpful"
            disabled={save.isPending}
            onClick={() => rate("up")}
          >
            <ThumbsUp size={15} />
          </button>
          <button
            type="button"
            className={`fb-btn ${rating === "down" ? "fb-btn--on fb-btn--down" : ""}`}
            aria-pressed={rating === "down"}
            aria-label="Not helpful"
            title="Not helpful"
            disabled={save.isPending}
            onClick={() => rate("down")}
          >
            <ThumbsDown size={15} />
          </button>
        </div>
        {saved && !commentOpen && (
          <button type="button" className="link-btn" onClick={() => setCommentOpen(true)}>
            {saved.comment ? "Edit comment" : "Add a comment"}
          </button>
        )}
      </div>
      {saved?.comment && !commentOpen && <p className="feedback__comment">“{saved.comment}”</p>}
      {save.isError && <p className="feedback__error">{save.error.message}</p>}
      {commentOpen && rating && (
        <form className="feedback__form" onSubmit={submitComment}>
          <label className="sr-only" htmlFor={`fb-comment-${message.id}`}>
            Comment
          </label>
          <textarea
            id={`fb-comment-${message.id}`}
            className="input"
            rows={2}
            maxLength={1000}
            placeholder={rating === "down" ? "What was wrong or missing?" : "What was useful?"}
            value={comment}
            onChange={(e) => setComment(e.target.value)}
            autoFocus
          />
          <div className="feedback__form-actions">
            <Button size="sm" variant="ghost" onClick={() => setCommentOpen(false)}>
              Cancel
            </Button>
            <Button size="sm" variant="primary" type="submit" loading={save.isPending}>
              Send comment
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
