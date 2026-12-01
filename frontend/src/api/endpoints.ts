import { api } from "./client";
import type {
  AskResponse,
  AuthResponse,
  Conversation,
  ConversationDetail,
  Feedback,
  KbDocument,
  Paginated,
  Rating,
  User,
  Workspace,
} from "./types";

/** Lists are paginated by DRF (20 per page): follow `next` links, up to 10 pages. */
async function list<T>(path: string): Promise<T[]> {
  const items: T[] = [];
  let next: string | null = path;
  for (let i = 0; next && i < 10; i++) {
    const page: Paginated<T> = await api<Paginated<T>>(next);
    items.push(...page.results);
    next = page.next ? page.next.slice(page.next.indexOf("/api/") + 4) : null;
  }
  return items;
}

export const auth = {
  login: (email: string, password: string) =>
    api<AuthResponse>("/auth/login/", { method: "POST", json: { email, password } }),
  register: (data: { email: string; password: string; first_name: string; last_name: string }) =>
    api<AuthResponse>("/auth/register/", { method: "POST", json: data }),
  logout: () => api<void>("/auth/logout/", { method: "POST" }),
  me: () => api<User>("/auth/me/"),
};

export const workspaces = {
  list: () => list<Workspace>("/workspaces/"),
  get: (id: number) => api<Workspace>(`/workspaces/${id}/`),
  create: (data: { name: string; description: string }) =>
    api<Workspace>("/workspaces/", { method: "POST", json: data }),
};

export const documents = {
  list: (ws: number) => list<KbDocument>(`/workspaces/${ws}/documents/`),
  upload: (ws: number, file: File) => {
    const form = new FormData();
    form.append("file", file);
    return api<KbDocument>(`/workspaces/${ws}/documents/`, { method: "POST", body: form });
  },
  reprocess: (ws: number, id: number) =>
    api<KbDocument>(`/workspaces/${ws}/documents/${id}/reprocess/`, { method: "POST" }),
  remove: (ws: number, id: number) => api<void>(`/workspaces/${ws}/documents/${id}/`, { method: "DELETE" }),
};

export const conversations = {
  list: (ws: number) => list<Conversation>(`/workspaces/${ws}/conversations/`),
  get: (ws: number, id: number) => api<ConversationDetail>(`/workspaces/${ws}/conversations/${id}/`),
  create: (ws: number, title = "") =>
    api<Conversation>(`/workspaces/${ws}/conversations/`, { method: "POST", json: { title } }),
  remove: (ws: number, id: number) => api<void>(`/workspaces/${ws}/conversations/${id}/`, { method: "DELETE" }),
  ask: (ws: number, id: number, question: string) =>
    api<AskResponse>(`/workspaces/${ws}/conversations/${id}/messages/`, { method: "POST", json: { question } }),
  feedback: (ws: number, id: number, messageId: number, rating: Rating, comment: string) =>
    api<Feedback>(`/workspaces/${ws}/conversations/${id}/messages/${messageId}/feedback/`, {
      method: "POST",
      json: { rating, comment },
    }),
};
