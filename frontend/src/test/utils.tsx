import { render } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient } from "@tanstack/react-query";
import { App } from "../App";
import { AppProviders } from "../AppProviders";
import type { Citation, KbDocument, Message, Workspace } from "../api/types";

type Handler = (body: unknown, url: URL) => { status?: number; json?: unknown } | Promise<{ status?: number; json?: unknown }>;
export interface Route {
  method: string;
  path: RegExp;
  handler: Handler;
}

export interface Call {
  method: string;
  path: string;
  body: unknown;
  headers: Headers;
}

/** Replaces fetch with an in-memory API. Unknown requests fail the test loudly. */
export function mockApi(routes: Route[]) {
  const calls: Call[] = [];
  const fetchMock = vi.fn(async (input: RequestInfo | URL, init: RequestInit = {}) => {
    const url = new URL(String(input), "http://localhost");
    const method = (init.method ?? "GET").toUpperCase();
    let body: unknown = init.body;
    if (typeof init.body === "string") body = JSON.parse(init.body);
    calls.push({ method, path: url.pathname, body, headers: new Headers(init.headers) });

    const route = routes.find((r) => r.method === method && r.path.test(url.pathname));
    if (!route) throw new Error(`Unmocked request: ${method} ${url.pathname}`);
    const { status = 200, json } = await route.handler(body, url);
    return new Response(json === undefined ? null : JSON.stringify(json), {
      status,
      headers: { "Content-Type": "application/json" },
    });
  });
  vi.stubGlobal("fetch", fetchMock);
  return calls;
}

export const page = <T,>(results: T[]) => ({ count: results.length, next: null, previous: null, results });

export function renderApp(path: string, { token }: { token?: string } = {}) {
  if (token) localStorage.setItem("kb.token", token);
  const client = new QueryClient({ defaultOptions: { queries: { retry: false }, mutations: { retry: false } } });
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppProviders client={client}>
        <App />
      </AppProviders>
    </MemoryRouter>,
  );
}

export const user = { id: 1, email: "demo@example.com", first_name: "Demo", last_name: "User", date_joined: "2026-12-01T10:00:00Z" };

export const workspace: Workspace = {
  id: 2,
  name: "Acme Support",
  description: "Return policy and warranty",
  owner: user.email,
  role: "owner",
  member_count: 1,
  created_at: "2026-12-01T10:00:00Z",
  updated_at: "2026-12-01T10:00:00Z",
};

export function doc(overrides: Partial<KbDocument> = {}): KbDocument {
  return {
    id: 10,
    title: "Handbook.pdf",
    file_type: "pdf",
    size_bytes: 2048,
    status: "ready",
    error: "",
    page_count: 3,
    chunk_count: 4,
    is_busy: false,
    uploaded_by: user.email,
    created_at: "2026-12-01T10:00:00Z",
    processed_at: "2026-12-01T10:00:05Z",
    ...overrides,
  };
}

export const citation: Citation = {
  number: 1,
  document_id: 10,
  document_title: "Handbook.pdf",
  page_number: 3,
  text: "Accidental damage and water damage are not covered.",
  score: 0.71,
  chunk_id: 99,
};

export function message(overrides: Partial<Message> = {}): Message {
  return {
    id: 1,
    role: "assistant",
    content: "",
    not_found: false,
    citations: [],
    feedback: null,
    created_at: "2026-12-01T10:00:00Z",
    ...overrides,
  };
}

/** The routes every signed-in workspace screen needs. */
export function workspaceRoutes({ documents = [doc()] }: { documents?: KbDocument[] } = {}): Route[] {
  return [
    { method: "GET", path: /^\/api\/auth\/me\/$/, handler: () => ({ json: user }) },
    { method: "GET", path: /^\/api\/workspaces\/$/, handler: () => ({ json: page([workspace]) }) },
    { method: "GET", path: /^\/api\/workspaces\/2\/$/, handler: () => ({ json: workspace }) },
    { method: "GET", path: /^\/api\/workspaces\/2\/documents\/$/, handler: () => ({ json: page(documents) }) },
    { method: "GET", path: /^\/api\/workspaces\/2\/conversations\/$/, handler: () => ({ json: page([]) }) },
  ];
}
