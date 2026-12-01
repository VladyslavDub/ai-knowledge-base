import { useRef, useState, type DragEvent } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FileText, FileType2, Loader2, MoreHorizontal, RotateCw, Trash2, Upload, UploadCloud } from "lucide-react";
import { documents } from "../../api/endpoints";
import { keys, useDocuments } from "../../api/queries";
import type { KbDocument, Workspace } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { Menu } from "../../components/Menu";
import { useToast } from "../../components/Toasts";
import { Alert, Button, ConfirmDialog, StatusBadge } from "../../components/ui";
import { formatBytes, formatRelative, MAX_UPLOAD_MB, validateUploadFile } from "../../lib/format";

interface Upload {
  key: string;
  name: string;
  size: number;
}

export function DocumentsPanel({ workspace }: { workspace: Workspace }) {
  const ws = workspace.id;
  const { user } = useAuth();
  const queryClient = useQueryClient();
  const notify = useToast();
  const { data, isPending, isError, error, refetch } = useDocuments(ws);
  const inputRef = useRef<HTMLInputElement>(null);
  const [uploads, setUploads] = useState<Upload[]>([]);
  const [uploadErrors, setUploadErrors] = useState<string[]>([]);
  const [dragging, setDragging] = useState(false);
  const [toDelete, setToDelete] = useState<KbDocument | null>(null);

  const refresh = () => queryClient.invalidateQueries({ queryKey: keys.documents(ws) });

  async function uploadFiles(files: File[]) {
    const errors: string[] = [];
    const valid = files.filter((file) => {
      const problem = validateUploadFile(file);
      if (problem) errors.push(problem);
      return !problem;
    });
    setUploadErrors(errors);

    // One at a time keeps the order predictable and stays under the upload rate limit.
    for (const file of valid) {
      const key = `${file.name}-${file.size}-${Math.random()}`;
      setUploads((list) => [...list, { key, name: file.name, size: file.size }]);
      try {
        const doc = await documents.upload(ws, file);
        queryClient.setQueryData<KbDocument[]>(keys.documents(ws), (list) => [doc, ...(list ?? [])]);
        notify(`${doc.title} uploaded. Processing has started.`);
      } catch (err) {
        setUploadErrors((list) => [...list, `${file.name}: ${(err as Error).message}`]);
      } finally {
        setUploads((list) => list.filter((u) => u.key !== key));
      }
    }
    refresh();
  }

  const reprocess = useMutation({
    mutationFn: (doc: KbDocument) => documents.reprocess(ws, doc.id),
    onSuccess: (doc) => {
      queryClient.setQueryData<KbDocument[]>(keys.documents(ws), (list) => list?.map((d) => (d.id === doc.id ? doc : d)));
      notify(`Processing ${doc.title} again`);
    },
    onError: (err) => notify(err.message, "danger"),
  });

  const remove = useMutation({
    mutationFn: (doc: KbDocument) => documents.remove(ws, doc.id),
    onSuccess: (_, doc) => {
      queryClient.setQueryData<KbDocument[]>(keys.documents(ws), (list) => list?.filter((d) => d.id !== doc.id));
      notify(`${doc.title} deleted`);
      setToDelete(null);
    },
    onError: (err) => notify(err.message, "danger"),
  });

  const canManage = (doc: KbDocument) => workspace.role === "owner" || doc.uploaded_by === user?.email;

  function onDrop(event: DragEvent) {
    event.preventDefault();
    setDragging(false);
    const files = Array.from(event.dataTransfer.files);
    if (files.length) void uploadFiles(files);
  }

  const docs = data ?? [];
  const readyCount = docs.filter((d) => d.status === "ready").length;
  const busyCount = docs.filter((d) => d.status === "pending" || d.status === "processing").length;

  return (
    <section
      className={`docs ${dragging ? "docs--dragging" : ""}`}
      aria-labelledby="docs-title"
      onDragOver={(event) => {
        event.preventDefault();
        setDragging(true);
      }}
      onDragLeave={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node)) setDragging(false);
      }}
      onDrop={onDrop}
    >
      <header className="docs__head">
        <div>
          <h2 id="docs-title" className="pane-title">
            Documents
          </h2>
          <p className="docs__summary" aria-live="polite">
            {data
              ? busyCount
                ? `${readyCount} ready, ${busyCount} processing`
                : `${readyCount} of ${docs.length} ready to answer`
              : " "}
          </p>
        </div>
        <Button size="sm" variant="primary" icon={<Upload size={15} />} onClick={() => inputRef.current?.click()}>
          Upload
        </Button>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.txt,application/pdf,text/plain"
          multiple
          hidden
          data-testid="file-input"
          onChange={(event) => {
            const files = Array.from(event.target.files ?? []);
            event.target.value = "";
            if (files.length) void uploadFiles(files);
          }}
        />
      </header>

      {uploadErrors.length > 0 && (
        <div className="docs__alerts">
          <Alert
            title={uploadErrors.length === 1 ? "A file wasn't uploaded" : `${uploadErrors.length} files weren't uploaded`}
            action={<Button size="sm" variant="ghost" onClick={() => setUploadErrors([])}>Dismiss</Button>}
          >
            <ul className="plain-list">
              {uploadErrors.map((message) => (
                <li key={message}>{message}</li>
              ))}
            </ul>
          </Alert>
        </div>
      )}

      <div className="docs__body">
        {isPending ? (
          <ul className="doc-list" aria-busy>
            {[0, 1, 2].map((i) => (
              <li key={i} className="skeleton doc-skeleton" />
            ))}
          </ul>
        ) : isError ? (
          <div className="docs__alerts">
            <Alert title="Couldn't load documents" action={<Button size="sm" onClick={() => refetch()}>Retry</Button>}>
              {error.message}
            </Alert>
          </div>
        ) : docs.length === 0 && uploads.length === 0 ? (
          <button type="button" className="dropzone" onClick={() => inputRef.current?.click()}>
            <UploadCloud size={28} aria-hidden />
            <span className="dropzone__title">Drop files here or browse</span>
            <span className="dropzone__hint">PDF or TXT, up to {MAX_UPLOAD_MB} MB each. Text must be selectable.</span>
          </button>
        ) : (
          <ul className="doc-list">
            {uploads.map((upload) => (
              <li key={upload.key} className="doc doc--uploading">
                <span className="doc__icon">
                  <Loader2 size={18} className="spin" aria-hidden />
                </span>
                <div className="doc__main">
                  <p className="doc__title">{upload.name}</p>
                  <p className="doc__meta">Uploading, {formatBytes(upload.size)}</p>
                </div>
              </li>
            ))}
            {docs.map((doc) => (
              <DocumentRow
                key={doc.id}
                doc={doc}
                canManage={canManage(doc)}
                onReprocess={() => reprocess.mutate(doc)}
                onDelete={() => setToDelete(doc)}
              />
            ))}
          </ul>
        )}
        {!isPending && !isError && docs.length === 0 && uploads.length === 0 && (
          <p className="docs__note">The assistant answers only from documents in this workspace.</p>
        )}
      </div>

      {dragging && (
        <div className="docs__drop-overlay" aria-hidden>
          <UploadCloud size={32} />
          <span>Drop to upload</span>
        </div>
      )}

      <ConfirmDialog
        open={toDelete !== null}
        title="Delete document?"
        confirmLabel="Delete document"
        loading={remove.isPending}
        onClose={() => setToDelete(null)}
        onConfirm={() => toDelete && remove.mutate(toDelete)}
      >
        <p>
          <strong>{toDelete?.title}</strong> and its search index will be removed. Past answers keep their quoted
          fragments. This can't be undone.
        </p>
      </ConfirmDialog>
    </section>
  );
}

function DocumentRow({
  doc,
  canManage,
  onReprocess,
  onDelete,
}: {
  doc: KbDocument;
  canManage: boolean;
  onReprocess: () => void;
  onDelete: () => void;
}) {
  const busy = doc.status === "pending" || doc.status === "processing";
  const meta = [
    doc.file_type.toUpperCase(),
    doc.file_type === "pdf" && doc.page_count ? `${doc.page_count} ${doc.page_count === 1 ? "page" : "pages"}` : null,
    formatBytes(doc.size_bytes),
  ]
    .filter(Boolean)
    .join(", ");

  return (
    <li className={`doc doc--${doc.status}`}>
      <span className="doc__icon" aria-hidden>
        {doc.file_type === "pdf" ? <FileText size={18} /> : <FileType2 size={18} />}
      </span>
      <div className="doc__main">
        <p className="doc__title" title={doc.title}>
          {doc.title}
        </p>
        <div className="doc__line">
          <StatusBadge status={doc.status} />
          <span className="doc__meta" title={`Added ${formatRelative(doc.created_at)}${doc.uploaded_by ? ` by ${doc.uploaded_by}` : ""}`}>
            {meta}
          </span>
        </div>
        {doc.status === "failed" && doc.error && <p className="doc__error">{doc.error}</p>}
      </div>
      <div className="doc__side">
        {canManage && (
          <Menu
            label={`Actions for ${doc.title}`}
            align="end"
            className="doc__menu"
            trigger={<MoreHorizontal size={16} aria-hidden />}
          >
            {(close) => (
              <>
                <button
                  type="button"
                  className="menu__item"
                  disabled={busy}
                  onClick={() => {
                    close();
                    onReprocess();
                  }}
                >
                  <RotateCw size={15} aria-hidden />
                  <span className="menu__item-text">Process again</span>
                </button>
                <button
                  type="button"
                  className="menu__item menu__item--danger"
                  onClick={() => {
                    close();
                    onDelete();
                  }}
                >
                  <Trash2 size={15} aria-hidden />
                  <span className="menu__item-text">Delete</span>
                </button>
              </>
            )}
          </Menu>
        )}
      </div>
    </li>
  );
}
