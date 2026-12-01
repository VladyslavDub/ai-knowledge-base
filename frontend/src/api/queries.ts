import { useQuery } from "@tanstack/react-query";
import { conversations, documents, workspaces } from "./endpoints";

export const keys = {
  workspaces: ["workspaces"] as const,
  workspace: (id: number) => ["workspaces", id] as const,
  documents: (ws: number) => ["workspaces", ws, "documents"] as const,
  conversations: (ws: number) => ["workspaces", ws, "conversations"] as const,
  conversation: (ws: number, id: number) => ["workspaces", ws, "conversations", id] as const,
};

/** How often document statuses are re-checked while something is still being processed. */
export const DOCUMENT_POLL_MS = 2500;

export const useWorkspaces = () => useQuery({ queryKey: keys.workspaces, queryFn: workspaces.list });

export const useWorkspace = (id: number) =>
  useQuery({ queryKey: keys.workspace(id), queryFn: () => workspaces.get(id), enabled: Number.isFinite(id) });

export const useDocuments = (ws: number) =>
  useQuery({
    queryKey: keys.documents(ws),
    queryFn: () => documents.list(ws),
    refetchInterval: (query) =>
      query.state.data?.some((d) => d.status === "pending" || d.status === "processing") ? DOCUMENT_POLL_MS : false,
  });

export const useConversations = (ws: number) =>
  useQuery({ queryKey: keys.conversations(ws), queryFn: () => conversations.list(ws) });

export const useConversation = (ws: number, id: number | null) =>
  useQuery({
    queryKey: keys.conversation(ws, id ?? 0),
    queryFn: () => conversations.get(ws, id!),
    enabled: id !== null,
  });
