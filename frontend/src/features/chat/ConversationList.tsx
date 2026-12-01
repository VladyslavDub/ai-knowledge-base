import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { MessageSquare, SquarePen, Trash2 } from "lucide-react";
import { conversations } from "../../api/endpoints";
import { keys, useConversations } from "../../api/queries";
import type { Conversation } from "../../api/types";
import { useToast } from "../../components/Toasts";
import { Button, ConfirmDialog } from "../../components/ui";
import { formatRelative } from "../../lib/format";

export function ConversationList({
  ws,
  activeId,
  onNavigate,
}: {
  ws: number;
  activeId: number | null;
  onNavigate?: () => void;
}) {
  const { data, isPending, isError, refetch } = useConversations(ws);
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const notify = useToast();
  const [toDelete, setToDelete] = useState<Conversation | null>(null);

  const remove = useMutation({
    mutationFn: (c: Conversation) => conversations.remove(ws, c.id),
    onSuccess: (_, c) => {
      queryClient.setQueryData<Conversation[]>(keys.conversations(ws), (list) => list?.filter((x) => x.id !== c.id));
      queryClient.removeQueries({ queryKey: keys.conversation(ws, c.id) });
      setToDelete(null);
      notify("Conversation deleted");
      if (c.id === activeId) navigate(`/w/${ws}`);
    },
    onError: (err) => notify(err.message, "danger"),
  });

  return (
    <nav className="convos" aria-label="Conversations">
      <div className="convos__head">
        <h2 className="pane-title">Conversations</h2>
        <Link
          to={`/w/${ws}`}
          className="btn btn--ghost btn--sm convos__new"
          aria-label="New conversation"
          title="New conversation"
          onClick={onNavigate}
        >
          <SquarePen size={16} aria-hidden />
        </Link>
      </div>
      {isPending ? (
        <div className="convos__list">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="skeleton convo-skeleton" />
          ))}
        </div>
      ) : isError ? (
        <div className="convos__empty">
          <p>Couldn't load conversations.</p>
          <Button size="sm" onClick={() => refetch()}>
            Retry
          </Button>
        </div>
      ) : data.length === 0 ? (
        <p className="convos__empty">Your questions and answers will be saved here.</p>
      ) : (
        <ul className="convos__list">
          {data.map((c) => (
            <li key={c.id} className="convo">
              <Link
                to={`/w/${ws}/c/${c.id}`}
                className="convo__link"
                aria-current={c.id === activeId ? "page" : undefined}
                onClick={onNavigate}
              >
                <MessageSquare size={15} aria-hidden className="convo__icon" />
                <span className="convo__text">
                  <span className="convo__title">{c.title || "New conversation"}</span>
                  <span className="convo__date">{formatRelative(c.updated_at)}</span>
                </span>
              </Link>
              <button
                type="button"
                className="convo__delete"
                aria-label={`Delete conversation ${c.title || "New conversation"}`}
                title="Delete"
                onClick={() => setToDelete(c)}
              >
                <Trash2 size={14} />
              </button>
            </li>
          ))}
        </ul>
      )}
      <ConfirmDialog
        open={toDelete !== null}
        title="Delete conversation?"
        confirmLabel="Delete conversation"
        loading={remove.isPending}
        onClose={() => setToDelete(null)}
        onConfirm={() => toDelete && remove.mutate(toDelete)}
      >
        <p>
          <strong>{toDelete?.title || "This conversation"}</strong> and its answers will be deleted. This can't be
          undone.
        </p>
      </ConfirmDialog>
    </nav>
  );
}
