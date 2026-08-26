export type User = {
  id: string;
  username: string;
  display_name: string | null;
  llm_provider: "llamacpp" | "anthropic";
  llm_model: string;
  preferred_llm_provider: "llamacpp" | "anthropic" | null;
};

export type LlmProviderOption = {
  id: "llamacpp" | "anthropic";
  label: string;
  model: string;
  available: boolean;
};

export type Session = {
  id: string;
  title: string | null;
  created_at: string;
  updated_at: string | null;
};

export type Citation = {
  chunk_id: string;
  episode_id: string;
  guest: string;
  title: string;
  youtube_url: string | null;
  excerpt: string;
  score: number;
};

export type Message = {
  id: string;
  session_id: string;
  role: "user" | "assistant";
  content: string;
  citations: Citation[] | null;
  metadata: Record<string, unknown> | null;
  created_at: string;
};

export type Artifact = {
  id: string;
  session_id: string;
  title: string;
  format: "markdown" | "html";
  content: string;
  created_at: string;
};

export type PublicConfig = {
  llm_provider: string;
  llm_model: string;
  default_llm_provider: string;
  llm_providers: LlmProviderOption[];
  rag_ready: boolean;
  rag_phase: string;
};

export type StreamEvent =
  | { event: "status"; data: { phase: string; retrieval_hits?: number } }
  | { event: "token"; data: { text: string } }
  | { event: "citation"; data: Citation }
  | { event: "progress"; data: { phase: string; chars: number } }
  | { event: "artifact"; data: { id: string; title: string; format: string } }
  | {
      event: "done";
      data: {
        message_id: string;
        citations: Citation[];
        artifact_id?: string;
        usage: { estimated_input_tokens: number; context_remaining: number };
      };
    }
  | { event: "error"; data: { detail: string } };

const API = "/api/v1";

type ApiErrorBody = { detail?: unknown };

function formatApiError(body: ApiErrorBody | null, status: number): string {
  const detail = body?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail
      .map((item) => {
        if (item && typeof item === "object" && "msg" in item) {
          const loc = Array.isArray(item.loc)
            ? item.loc.filter((part: unknown) => part !== "body").join(".")
            : "";
          return loc ? `${loc}: ${String(item.msg)}` : String(item.msg);
        }
        return String(item);
      })
      .join("; ");
  }
  if (status === 401) return "Please sign in to continue.";
  if (status === 503) return "Backend is up but the database is unavailable.";
  return `Request failed (${status})`;
}

function networkErrorMessage(): string {
  return "Cannot reach the API. Start the backend with: cd backend && uv run uvicorn app.main:app --reload --port 8000";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API}${path}`, {
      credentials: "include",
      headers: { "Content-Type": "application/json", ...init?.headers },
      ...init,
    });
  } catch {
    throw new Error(networkErrorMessage());
  }

  if (!response.ok) {
    const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
    throw new Error(formatApiError(body, response.status));
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  me: () => request<User>("/auth/me"),
  login: (username: string, password: string) =>
    request<User>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    }),
  register: (username: string, password: string, display_name?: string) =>
    request<User>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ username, password, display_name }),
    }),
  updateLlmProvider: (provider: "llamacpp" | "anthropic") =>
    request<User>("/auth/me/llm-provider", {
      method: "PATCH",
      body: JSON.stringify({ provider }),
    }),
  logout: () => request("/auth/logout", { method: "POST" }),
  sessions: () => request<Session[]>("/sessions"),
  createSession: (title?: string) =>
    request<Session>("/sessions", {
      method: "POST",
      body: JSON.stringify({ title: title || null }),
    }),
  deleteSession: (id: string) =>
    request<void>(`/sessions/${id}`, { method: "DELETE" }),
  messages: (id: string) => request<Message[]>(`/sessions/${id}/messages`),
  artifacts: (id: string) => request<Artifact[]>(`/sessions/${id}/artifacts`),
  artifact: (id: string) => request<Artifact>(`/artifacts/${id}`),
  config: () => request<PublicConfig>("/config"),
};

function parseSseBlock(block: string): StreamEvent | null {
  let event = "message";
  const data: string[] = [];
  for (const line of block.split(/\r?\n/)) {
    if (line.startsWith("event:")) event = line.slice(6).trim();
    if (line.startsWith("data:")) data.push(line.slice(5).trim());
  }
  if (!data.length) return null;
  try {
    return { event, data: JSON.parse(data.join("\n")) } as StreamEvent;
  } catch {
    return null;
  }
}

export async function streamChat(
  sessionId: string,
  content: string,
  mode: "chat" | "ship30" | "artifact",
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal,
): Promise<"done" | "closed"> {
  let response: Response;
  try {
    response = await fetch(`${API}/sessions/${sessionId}/chat`, {
      method: "POST",
      credentials: "include",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
      },
      body: JSON.stringify({ content, mode }),
      signal,
    });
  } catch (reason) {
    if (signal?.aborted) throw reason;
    throw new Error(networkErrorMessage());
  }

  if (!response.ok || !response.body) {
    const body = (await response.json().catch(() => null)) as ApiErrorBody | null;
    throw new Error(formatApiError(body, response.status));
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let sawDone = false;
  // Force a blocked reader.read() to reject the moment the caller aborts,
  // instead of waiting for the next server chunk.
  const onAbort = () => {
    reader.cancel().catch(() => undefined);
  };
  if (signal) {
    if (signal.aborted) onAbort();
    else signal.addEventListener("abort", onAbort, { once: true });
  }
  try {
    while (true) {
      if (signal?.aborted) {
        await reader.cancel().catch(() => undefined);
        throw new DOMException("Aborted", "AbortError");
      }
      const { value, done } = await reader.read();
      buffer += decoder.decode(value, { stream: !done });
      const blocks = buffer.split(/\r?\n\r?\n/);
      buffer = blocks.pop() || "";
      for (const block of blocks) {
        const parsed = parseSseBlock(block);
        if (!parsed) continue;
        onEvent(parsed);
        if (parsed.event === "done") {
          sawDone = true;
          await reader.cancel();
          return "done";
        }
      }
      if (done) break;
    }
    if (buffer.trim()) {
      const parsed = parseSseBlock(buffer);
      if (parsed) {
        onEvent(parsed);
        if (parsed.event === "done") return "done";
      }
    }
  } finally {
    signal?.removeEventListener("abort", onAbort);
    reader.releaseLock();
  }
  return sawDone ? "done" : "closed";
}

export async function checkBackendHealth(): Promise<boolean> {
  try {
    const response = await fetch("/health");
    return response.ok;
  } catch {
    return false;
  }
}
