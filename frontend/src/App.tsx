import { useCallback, useEffect, useState } from "react";
import { FileText, LoaderCircle, Radio, RefreshCw } from "lucide-react";
import AuthScreen from "@/components/AuthScreen";
import ArtifactPanel from "@/components/ArtifactPanel";
import ChatThread from "@/components/ChatThread";
import Composer from "@/components/Composer";
import Sidebar from "@/components/Sidebar";
import {
  api,
  streamChat,
  type Artifact,
  type Message,
  type PublicConfig,
  type Session,
  type User,
} from "@/lib/api";

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [checkingAuth, setCheckingAuth] = useState(true);
  const [sessions, setSessions] = useState<Session[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [streamingText, setStreamingText] = useState("");
  const [phase, setPhase] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [config, setConfig] = useState<PublicConfig | null>(null);
  const [artifact, setArtifact] = useState<Artifact | null>(null);
  const [sessionArtifacts, setSessionArtifacts] = useState<Artifact[]>([]);
  const [contextRemaining, setContextRemaining] = useState<number>();

  const loadSessions = useCallback(async () => {
    const result = await api.sessions();
    setSessions(result);
    return result;
  }, []);

  useEffect(() => {
    Promise.all([api.me(), api.config()])
      .then(([profile, publicConfig]) => {
        setUser(profile);
        setConfig(publicConfig);
        return loadSessions();
      })
      .catch(() => undefined)
      .finally(() => setCheckingAuth(false));
  }, [loadSessions]);

  async function selectSession(id: string) {
    setActiveId(id);
    setArtifact(null);
    setError("");
    const [nextMessages, artifacts] = await Promise.all([api.messages(id), api.artifacts(id)]);
    setMessages(nextMessages);
    setSessionArtifacts(artifacts);
  }

  async function createSession() {
    const session = await api.createSession();
    setSessions((items) => [session, ...items]);
    setActiveId(session.id);
    setMessages([]);
    setSessionArtifacts([]);
    setArtifact(null);
    return session.id;
  }

  async function deleteSession(id: string) {
    await api.deleteSession(id);
    const next = sessions.filter((session) => session.id !== id);
    setSessions(next);
    if (activeId === id) {
      setActiveId(null);
      setMessages([]);
      setArtifact(null);
    }
  }

  async function send(content: string, mode: "chat" | "ship30" | "artifact") {
    setBusy(true);
    setError("");
    setStreamingText("");
    setPhase("Searching transcripts…");
    let sessionId = activeId;
    try {
      if (!sessionId) sessionId = await createSession();
      const optimistic: Message = {
        id: `optimistic-${Date.now()}`,
        session_id: sessionId,
        role: "user",
        content,
        citations: null,
        metadata: { mode },
        created_at: new Date().toISOString(),
      };
      setMessages((items) => [...items, optimistic]);

      await streamChat(sessionId, content, mode, (event) => {
        if (event.event === "status") {
          setPhase(event.data.phase === "retrieving" ? "Searching transcripts…" : "Writing grounded answer…");
        } else if (event.event === "token") {
          setPhase("");
          setStreamingText((text) => text + event.data.text);
        } else if (event.event === "error") {
          setError(event.data.detail);
        } else if (event.event === "artifact") {
          api.artifact(event.data.id).then(setArtifact).catch(() => undefined);
        } else if (event.event === "done") {
          setContextRemaining(event.data.usage.context_remaining);
        }
      });
      setMessages(await api.messages(sessionId));
      setSessionArtifacts(await api.artifacts(sessionId));
      await loadSessions();
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to send message");
      setMessages((items) => items.filter((item) => !item.id.startsWith("optimistic-")));
    } finally {
      setStreamingText("");
      setPhase("");
      setBusy(false);
    }
  }

  async function logout() {
    await api.logout();
    setUser(null);
    setSessions([]);
    setMessages([]);
  }

  if (checkingAuth) {
    return <div className="boot"><LoaderCircle className="spin" /><span>Opening workspace…</span></div>;
  }

  if (!user) {
    return <AuthScreen onAuthenticated={(profile) => {
      setUser(profile);
      api.config().then(setConfig);
      loadSessions();
    }} />;
  }

  return (
    <div className={`app-shell ${artifact ? "with-artifact" : ""}`}>
      <Sidebar
        user={user}
        sessions={sessions}
        activeId={activeId}
        onCreate={createSession}
        onSelect={selectSession}
        onDelete={deleteSession}
        onLogout={logout}
      />
      <main className="chat-shell">
        <header className="topbar">
          <div>
            <p className="eyebrow">Research workspace</p>
            <h1>{sessions.find((session) => session.id === activeId)?.title || "New conversation"}</h1>
          </div>
          <div className="header-actions">
            {!!sessionArtifacts.length && (
              <button className="artifact-button" onClick={() => setArtifact(sessionArtifacts[0])}>
                <FileText size={15} /> {sessionArtifacts.length} artifact{sessionArtifacts.length > 1 ? "s" : ""}
              </button>
            )}
            <div className={`provider-badge ${config?.rag_ready ? "ready" : ""}`}>
              <Radio size={13} />
              <span>{config?.llm_model || "model"}</span>
              <i />
            </div>
          </div>
        </header>

        {!config?.rag_ready && config && (
          <div className="rag-banner">
            <RefreshCw className={config.rag_phase === "ingesting" ? "spin" : ""} size={15} />
            Knowledge base is {config.rag_phase}; chat will improve when ingestion finishes.
          </div>
        )}
        {error && <div className="error-banner chat-error">{error}</div>}

        <ChatThread
          messages={messages}
          streamingText={streamingText}
          phase={phase}
          onSuggestion={(prompt) => send(prompt, prompt.includes("Ship 30") ? "ship30" : "chat")}
        />
        <Composer disabled={busy} contextRemaining={contextRemaining} onSend={send} />
      </main>
      {artifact && <ArtifactPanel artifact={artifact} onClose={() => setArtifact(null)} />}
    </div>
  );
}
