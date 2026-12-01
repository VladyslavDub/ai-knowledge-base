// Thin fetch wrapper: token auth, JSON, and DRF error messages turned into readable text.

const API_BASE = "/api";
const TOKEN_KEY = "kb.token";

export class ApiError extends Error {
  readonly status: number;
  /** Field errors from DRF validation, e.g. { email: ["Enter a valid email address."] }. */
  readonly fields: Record<string, string[]>;

  constructor(status: number, message: string, fields: Record<string, string[]> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fields = fields;
  }

  /** The AI provider is down, rate-limited or not configured (503 from chat and search). */
  get isAiUnavailable() {
    return this.status === 503;
  }
}

export const tokenStore = {
  get(): string | null {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set(token: string | null) {
    try {
      if (token) localStorage.setItem(TOKEN_KEY, token);
      else localStorage.removeItem(TOKEN_KEY);
    } catch {
      // Storage can be blocked (private mode); the session then lasts until reload.
    }
  },
};

let onUnauthorized: (() => void) | null = null;

/** Called once by the auth provider so an expired token logs the user out everywhere. */
export function setUnauthorizedHandler(handler: (() => void) | null) {
  onUnauthorized = handler;
}

function messageFrom(status: number, body: unknown): { message: string; fields: Record<string, string[]> } {
  const fields: Record<string, string[]> = {};
  let message = "";

  if (body && typeof body === "object" && !Array.isArray(body)) {
    for (const [key, value] of Object.entries(body as Record<string, unknown>)) {
      const list = Array.isArray(value) ? value.map(String) : [String(value)];
      if (key === "detail" || key === "non_field_errors") message ||= list[0];
      else fields[key] = list;
    }
    if (!message) {
      const first = Object.entries(fields)[0];
      if (first) message = first[1][0];
    }
  } else if (Array.isArray(body) && body.length) {
    message = String(body[0]);
  }

  if (!message) {
    if (status === 0) message = "Can't reach the server. Check your connection and try again.";
    else if (status === 429) message = "Too many requests. Wait a minute and try again.";
    else if (status === 503) message = "The AI assistant is temporarily unavailable.";
    else if (status >= 500) message = "The server ran into a problem. Try again in a moment.";
    else if (status === 404) message = "Not found.";
    else message = "Something went wrong.";
  }
  return { message, fields };
}

export async function api<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = init;
  const finalHeaders = new Headers(headers);
  finalHeaders.set("Accept", "application/json");
  const token = tokenStore.get();
  if (token) finalHeaders.set("Authorization", `Token ${token}`);

  let body = rest.body;
  if (json !== undefined) {
    finalHeaders.set("Content-Type", "application/json");
    body = JSON.stringify(json);
  }

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...rest, headers: finalHeaders, body });
  } catch {
    const { message } = messageFrom(0, null);
    throw new ApiError(0, message);
  }

  if (response.status === 204) return undefined as T;

  const text = await response.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text);
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && token) onUnauthorized?.();
    const { message, fields } = messageFrom(response.status, data);
    throw new ApiError(response.status, message, fields);
  }
  return data as T;
}
