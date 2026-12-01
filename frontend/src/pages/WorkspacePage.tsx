import { useCallback, useEffect, useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { FolderOpen, History, X } from "lucide-react";
import { ApiError } from "../api/client";
import { useConversation, useDocuments, useWorkspace } from "../api/queries";
import { AppHeader } from "../components/AppHeader";
import { Alert, Button, IconButton, Spinner } from "../components/ui";
import { DocumentsPanel } from "../features/documents/DocumentsPanel";
import { ChatView, type ActiveSource } from "../features/chat/ChatView";
import { ConversationList } from "../features/chat/ConversationList";
import { SourcePanel } from "../features/chat/SourcePanel";

type Drawer = "documents" | "history" | null;

export function WorkspacePage() {
  const params = useParams();
  const ws = Number(params.workspaceId);
  const conversationId = params.conversationId ? Number(params.conversationId) : null;
  const location = useLocation();

  const workspace = useWorkspace(ws);
  const docs = useDocuments(ws);
  const conversation = useConversation(ws, conversationId);
  const [activeSource, setActiveSource] = useState<ActiveSource | null>(null);
  const [drawer, setDrawer] = useState<Drawer>(null);

  // Close drawers and the source panel when moving to another conversation.
  useEffect(() => {
    setActiveSource(null);
    setDrawer(null);
  }, [location.pathname]);

  const closeSource = useCallback(() => setActiveSource(null), []);

  if (workspace.isPending) {
    return (
      <div className="page-center">
        <Spinner label="Loading workspace" />
      </div>
    );
  }

  if (workspace.isError) {
    const missing = workspace.error instanceof ApiError && workspace.error.status === 404;
    return (
      <div className="shell">
        <AppHeader />
        <main className="ws-page">
          <Alert
            title={missing ? "Workspace not found" : "Couldn't load this workspace"}
            action={
              <Link to="/" className="btn btn--secondary btn--sm">
                All workspaces
              </Link>
            }
          >
            {missing ? "It may have been deleted, or you're not a member." : workspace.error.message}
          </Alert>
        </main>
      </div>
    );
  }

  const sourceMessage = activeSource
    ? conversation.data?.messages.find((m) => m.id === activeSource.messageId)
    : undefined;
  const readyDocuments = (docs.data ?? []).filter((d) => d.status === "ready");

  return (
    <div className="shell shell--app">
      <AppHeader
        current={workspace.data}
        start={
          <IconButton label="Show documents" className="only-narrow" onClick={() => setDrawer("documents")}>
            <FolderOpen size={19} />
          </IconButton>
        }
      />
      <div className={`workspace ${sourceMessage ? "workspace--with-source" : ""}`}>
        <aside
          className={`workspace__docs ${drawer === "documents" ? "is-open" : ""}`}
          aria-label="Documents"
        >
          <div className="drawer-close only-narrow">
            <IconButton label="Close documents" onClick={() => setDrawer(null)}>
              <X size={18} />
            </IconButton>
          </div>
          <DocumentsPanel workspace={workspace.data} />
        </aside>

        <aside className={`workspace__history ${drawer === "history" ? "is-open" : ""}`}>
          <div className="drawer-close only-medium">
            <IconButton label="Close conversations" onClick={() => setDrawer(null)}>
              <X size={18} />
            </IconButton>
          </div>
          <ConversationList ws={ws} activeId={conversationId} onNavigate={() => setDrawer(null)} />
        </aside>

        <main className="workspace__chat">
          <ChatView
            ws={ws}
            conversationId={conversationId}
            readyDocuments={readyDocuments}
            documentsLoaded={docs.isSuccess}
            activeSource={activeSource}
            onOpenSource={setActiveSource}
            toolbar={
              <Button
                size="sm"
                variant="ghost"
                className="only-medium"
                icon={<History size={16} />}
                onClick={() => setDrawer("history")}
              >
                History
              </Button>
            }
          />
        </main>

        {sourceMessage && activeSource && (
          <div className="workspace__source">
            <SourcePanel
              citations={sourceMessage.citations}
              activeNumber={activeSource.number}
              onSelect={(number) => setActiveSource({ messageId: activeSource.messageId, number })}
              onClose={closeSource}
            />
          </div>
        )}

        {(drawer || sourceMessage) && (
          <div
            className={`scrim ${drawer ? "scrim--drawer" : "scrim--source"}`}
            aria-hidden
            onClick={() => {
              setDrawer(null);
              setActiveSource(null);
            }}
          />
        )}
      </div>
    </div>
  );
}
