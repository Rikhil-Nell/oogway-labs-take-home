export type User = {
  id: string;
  username: string;
  display_name: string | null;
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
  rag_ready: boolean;
  rag_phase: string;
};

export type StreamEvent =
  | { event: "status"; data: { phase: string; retrieval_hits?: number } }
  | { event: "token"; data: { text: string } }
  | { event: "citation"; data: Citation }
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

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API}${path}`, {
    credentials: "include",
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${response.status})`);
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
  return { event, data: JSON.parse(data.join("\n")) } as StreamEvent;
}

export async function streamChat(
  sessionId: string,
  content: string,
  mode: "chat" | "ship30" | "artifact",
  onEvent: (event: StreamEvent) => void,
): Promise<void> {
  const response = await fetch(`${API}/sessions/${sessionId}/chat`, {
    method: "POST",
    credentials: "include",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify({ content, mode }),
  });
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => ({}));
    throw new Error(body.detail || `Chat failed (${response.status})`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    buffer += decoder.decode(value, { stream: !done });
    const blocks = buffer.split(/\r?\n\r?\n/);
    buffer = blocks.pop() || "";
    for (const block of blocks) {
      const parsed = parseSseBlock(block);
      if (parsed) onEvent(parsed);
    }
    if (done) break;
  }
  if (buffer.trim()) {
    const parsed = parseSseBlock(buffer);
    if (parsed) onEvent(parsed);
  }
}
