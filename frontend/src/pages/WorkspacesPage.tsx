import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ChevronRight, FolderPlus, Library, Plus, Users } from "lucide-react";
import { ApiError } from "../api/client";
import { workspaces } from "../api/endpoints";
import { keys, useWorkspaces } from "../api/queries";
import { useAuth } from "../auth/AuthContext";
import { AppHeader } from "../components/AppHeader";
import { Alert, Button, EmptyState, Field, Modal, Spinner, TextAreaField } from "../components/ui";
import { useToast } from "../components/Toasts";
import { formatRelative } from "../lib/format";

export function WorkspacesPage() {
  const { user } = useAuth();
  const { data, isPending, isError, error, refetch } = useWorkspaces();
  const [creating, setCreating] = useState(false);

  return (
    <div className="shell">
      <AppHeader />
      <main className="ws-page">
        <div className="ws-page__head">
          <div>
            <h1 className="ws-page__title">{user?.first_name ? `Welcome back, ${user.first_name}` : "Your workspaces"}</h1>
            <p className="ws-page__lead">
              A workspace holds one team's documents and conversations. Members only see what's inside their own
              workspaces.
            </p>
          </div>
          {data && data.length > 0 && (
            <Button variant="primary" icon={<Plus size={16} />} onClick={() => setCreating(true)}>
              New workspace
            </Button>
          )}
        </div>

        {isPending ? (
          <div className="ws-list ws-list--loading" aria-busy>
            {[0, 1, 2].map((i) => (
              <div key={i} className="skeleton ws-row-skeleton" />
            ))}
            <span className="sr-only">
              <Spinner label="Loading workspaces" />
            </span>
          </div>
        ) : isError ? (
          <Alert
            title="Couldn't load your workspaces"
            action={<Button size="sm" onClick={() => refetch()}>Try again</Button>}
          >
            {error.message}
          </Alert>
        ) : data.length === 0 ? (
          <div className="panel">
            <EmptyState
              icon={<Library size={28} />}
              title="Create your first workspace"
              action={
                <Button variant="primary" icon={<FolderPlus size={16} />} onClick={() => setCreating(true)}>
                  Create workspace
                </Button>
              }
            >
              Start with one team, for example "Customer support", then upload its policies and manuals.
            </EmptyState>
          </div>
        ) : (
          <ul className="ws-list">
            {data.map((ws) => (
              <li key={ws.id}>
                <Link to={`/w/${ws.id}`} className="ws-row">
                  <span className="ws-row__avatar" aria-hidden>
                    {ws.name.slice(0, 1).toUpperCase()}
                  </span>
                  <span className="ws-row__main">
                    <span className="ws-row__name">{ws.name}</span>
                    <span className="ws-row__desc">{ws.description || "No description"}</span>
                  </span>
                  <span className="ws-row__meta">
                    <span className={`role role--${ws.role}`}>{ws.role === "owner" ? "Owner" : "Member"}</span>
                    <span className="ws-row__members">
                      <Users size={14} aria-hidden /> {ws.member_count}
                    </span>
                    <span className="ws-row__date">Updated {formatRelative(ws.updated_at)}</span>
                  </span>
                  <ChevronRight size={18} className="ws-row__chevron" aria-hidden />
                </Link>
              </li>
            ))}
          </ul>
        )}
      </main>
      <CreateWorkspaceDialog open={creating} onClose={() => setCreating(false)} />
    </div>
  );
}

function CreateWorkspaceDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const notify = useToast();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [nameError, setNameError] = useState("");

  const create = useMutation({
    mutationFn: workspaces.create,
    onSuccess: (ws) => {
      queryClient.invalidateQueries({ queryKey: keys.workspaces });
      notify(`Workspace "${ws.name}" created`);
      close();
      navigate(`/w/${ws.id}`);
    },
    onError: (error) => {
      if (error instanceof ApiError && error.fields.name) setNameError(error.fields.name[0]);
    },
  });

  function close() {
    setName("");
    setDescription("");
    setNameError("");
    create.reset();
    onClose();
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!name.trim()) {
      setNameError("Give the workspace a name.");
      return;
    }
    create.mutate({ name: name.trim(), description: description.trim() });
  }

  const formError = create.error && !(create.error instanceof ApiError && create.error.fields.name) ? create.error.message : "";

  return (
    <Modal
      open={open}
      title="New workspace"
      onClose={close}
      footer={
        <>
          <Button onClick={close}>Cancel</Button>
          <Button variant="primary" type="submit" form="create-workspace" loading={create.isPending}>
            Create workspace
          </Button>
        </>
      }
    >
      <form id="create-workspace" className="stack" onSubmit={onSubmit} noValidate>
        {formError && <Alert title={formError} />}
        <Field
          label="Name"
          value={name}
          maxLength={120}
          placeholder="Customer support"
          onChange={(e) => {
            setName(e.target.value);
            setNameError("");
          }}
          error={nameError}
          autoFocus
        />
        <TextAreaField
          label="Description (optional)"
          value={description}
          maxLength={500}
          placeholder="Refund rules, shipping, product manuals"
          onChange={(e) => setDescription(e.target.value)}
        />
      </form>
    </Modal>
  );
}
