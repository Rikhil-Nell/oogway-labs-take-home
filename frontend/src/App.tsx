import { useCallback, useEffect, useRef, useState } from "react";
import { FileText, LoaderCircle, Radio, RefreshCw } from "lucide-react";
import AuthScreen from "@/components/AuthScreen";
import ArtifactPanel from "@/components/ArtifactPanel";
import ChatThread from "@/components/ChatThread";
import Composer from "@/components/Composer";
import ProviderToggle from "@/components/ProviderToggle";
import Sidebar from "@/components/Sidebar";
import {
  api,
  streamChat,
  type Artifact,
  type Citation,
  type Message,
  type PublicConfig,
  type Session,
  type User,
} from "@/lib/api";
import { useBackendOnline } from "@/lib/useBackendOnline";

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
  const [backendOnline, setBackendOnline] = useState(true);
  const [providerBusy, setProviderBusy] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [streamingSessionId, setStreamingSessionId] = useState<string | null>(null);
  const [streamingCitations, setStreamingCitations] = useState<Citation[]>([]);
  const [isReceivingStream, setIsReceivingStream] = useState(false);
  const streamingTextRef = useRef("");
  const streamingCitationsRef = useRef<Citation[]>([]);
  const streamingModeRef = useRef<"chat" | "ship30" | "artifact">("chat");
  const streamAbortRef = useRef<AbortController | null>(null);
  const lastStreamEventRef = useRef(0);
  const activeIdRef = useRef<string | null>(null);
  const sessionLoadTokenRef = useRef(0);
  const artifactStartedRef = useRef<number | null>(null);
  const artifactDraftCharsRef = useRef(0);
  const artifactProgressTimerRef = useRef<number | null>(null);

  useBackendOnline(setBackendOnline);

  const loadSessions = useCallback(async () => {
    const result = await api.sessions();
    setSessions(result);
    return result;
  }, []);

  useEffect(() => {
    async function boot() {
      try {
        const profile = await api.me();
        setUser(profile);
        await loadSessions();
      } catch {
        // not signed in
      }

      try {
        setConfig(await api.config());
      } catch {
        setConfig({
          llm_provider: "unknown",
          llm_model: "offline",
          default_llm_provider: "llamacpp",
          llm_providers: [],
          rag_ready: false,
          rag_phase: "unavailable",
        });
      }

      setCheckingAuth(false);
    }
    void boot();
  }, [loadSessions]);

  function resetStreamingState() {
    streamingTextRef.current = "";
    streamingCitationsRef.current = [];
    artifactStartedRef.current = null;
    artifactDraftCharsRef.current = 0;
    if (artifactProgressTimerRef.current !== null) {
      window.clearInterval(artifactProgressTimerRef.current);
      artifactProgressTimerRef.current = null;
    }
    setStreamingText("");
    setStreamingCitations([]);
    setPhase("");
    setStreamingSessionId(null);
    setIsReceivingStream(false);
  }

  function updateArtifactPhase() {
    if (!artifactStartedRef.current) return;
    const seconds = Math.max(1, Math.floor((Date.now() - artifactStartedRef.current) / 1000));
    const chars = artifactDraftCharsRef.current;
    setPhase(
      chars > 0
        ? `Creating artifact… ${seconds}s · ${chars.toLocaleString()} chars drafted`
        : `Creating artifact… ${seconds}s`,
    );
  }

  function reconcileMessages(persisted: Message[], local: Message[]): Message[] {
    const seen = new Set(persisted.map((item) => item.id));
    const extras = local.filter(
      (item) => !seen.has(item.id) && item.role === "assistant" && item.content.trim(),
    );
    if (!extras.length) return persisted;
    return [...persisted, ...extras].sort(
      (left, right) => new Date(left.created_at).getTime() - new Date(right.created_at).getTime(),
    );
  }

  function finalizeStreamingResponse(
    sessionId: string,
    messageId: string,
    mode: "chat" | "ship30" | "artifact",
    citations?: Citation[],
  ) {
    const content = streamingTextRef.current;
    if (!content.trim()) return false;
    const resolved = citations?.length ? citations : streamingCitationsRef.current;
    appendAssistantMessage(sessionId, messageId, content, resolved, mode);
    resetStreamingState();
    setBusy(false);
    return true;
  }

  function appendAssistantMessage(
    sessionId: string,
    messageId: string,
    content: string,
    citations: Citation[],
    mode: "chat" | "ship30" | "artifact",
    metadata?: Record<string, unknown>,
  ) {
    const assistant: Message = {
      id: messageId,
      session_id: sessionId,
      role: "assistant",
      content,
      citations: citations.length ? citations : null,
      metadata: { mode, ...metadata },
      created_at: new Date().toISOString(),
    };
    setMessages((items) => {
      const withoutDupes = items.filter((item) => item.id !== messageId);
      return [...withoutDupes, assistant];
    });
  }

  function abortActiveStream() {
    streamAbortRef.current?.abort();
    streamAbortRef.current = null;
  }

  // Tear down whatever stream is currently running (session switch, new chat, etc.).
  // Preserves any partially-streamed chat answer into its own session first.
  function leaveActiveStream() {
    if (
      streamingSessionId &&
      streamingModeRef.current !== "artifact" &&
      streamingTextRef.current.trim()
    ) {
      finalizeStreamingResponse(
        streamingSessionId,
        `local-${Date.now()}`,
        streamingModeRef.current,
      );
    }
    // Always abort in-flight work, regardless of the stale `busy` closure.
    abortActiveStream();
    setBusy(false);
    resetStreamingState();
  }

  async function selectSession(id: string) {
    // Re-selecting the current session is a no-op (never abort its own stream).
    if (id === activeIdRef.current) return;

    leaveActiveStream();

    activeIdRef.current = id;
    const token = ++sessionLoadTokenRef.current;
    setActiveId(id);
    setArtifact(null);
    setError("");

    try {
      const [nextMessages, artifacts] = await Promise.all([api.messages(id), api.artifacts(id)]);
      // Ignore if the user switched again (or a newer load started) while awaiting.
      if (sessionLoadTokenRef.current !== token || activeIdRef.current !== id) return;
      setMessages(nextMessages);
      setSessionArtifacts(artifacts);
    } catch (reason) {
      if (sessionLoadTokenRef.current !== token) return;
      setError(reason instanceof Error ? reason.message : "Unable to load session");
    }
  }

  async function createSession() {
    const session = await api.createSession();
    setSessions((items) => [session, ...items]);
    activeIdRef.current = session.id;
    sessionLoadTokenRef.current++;
    setActiveId(session.id);
    setMessages([]);
    setSessionArtifacts([]);
    setArtifact(null);
    return session.id;
  }

  // UI entry point for the "New research" button — must stop any running stream
  // first, otherwise the old run keeps `busy` true and freezes the new chat.
  async function startNewSession() {
    leaveActiveStream();
    return createSession();
  }

  async function deleteSession(id: string) {
    await api.deleteSession(id);
    const next = sessions.filter((session) => session.id !== id);
    setSessions(next);
    if (activeIdRef.current === id) {
      activeIdRef.current = null;
      sessionLoadTokenRef.current++;
      setActiveId(null);
      setMessages([]);
      setArtifact(null);
    }
  }

  async function openArtifact(artifactId: string) {
    try {
      setArtifact(await api.artifact(artifactId));
    } catch {
      // ignore
    }
  }

  async function send(content: string, mode: "chat" | "ship30" | "artifact") {
    abortActiveStream();
    const abort = new AbortController();
    streamAbortRef.current = abort;
    // Only the currently-owning stream is allowed to mutate shared UI state.
    // Prevents an aborted/older run's callbacks or finally from clobbering a newer send.
    const isCurrent = () => streamAbortRef.current === abort;

    setBusy(true);
    setError("");
    resetStreamingState();
    setPhase(mode === "artifact" ? "Creating artifact…" : "Searching transcripts…");
    streamingModeRef.current = mode;
    lastStreamEventRef.current = Date.now();
    if (mode === "artifact") {
      artifactStartedRef.current = Date.now();
      artifactDraftCharsRef.current = 0;
      artifactProgressTimerRef.current = window.setInterval(updateArtifactPhase, 1000);
    }

    let sessionId: string | null = activeId;
    const idleTimer = window.setInterval(() => {
      if (!streamingTextRef.current.trim()) return;
      if (Date.now() - lastStreamEventRef.current < 4000) return;
      abort.abort();
    }, 500);

    try {
      if (!sessionId) sessionId = await createSession();
      setStreamingSessionId(sessionId);
      setIsReceivingStream(true);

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

      let finalized = false;
      let pendingArtifact: { id: string; title: string; format: string } | null = null;
      const streamResult = await streamChat(sessionId, content, mode, (event) => {
        if (!isCurrent()) return;
        lastStreamEventRef.current = Date.now();
        if (event.event === "status") {
          if (mode === "artifact") {
            const model =
              "model" in event.data && typeof event.data.model === "string"
                ? ` · ${event.data.model}`
                : "";
            updateArtifactPhase();
            if (model) setPhase((current) => current.replace(/ · claude[^\s]*/i, "") + model);
          } else if (event.data.phase === "planning") {
            setPhase("Thinking…");
          } else {
            setPhase(event.data.phase === "retrieving" ? "Searching transcripts…" : "Writing grounded answer…");
          }
        } else if (event.event === "citation") {
          streamingCitationsRef.current = [...streamingCitationsRef.current, event.data];
          setStreamingCitations(streamingCitationsRef.current);
        } else if (event.event === "progress") {
          if (mode !== "artifact") return;
          artifactDraftCharsRef.current = event.data.chars;
          updateArtifactPhase();
        } else if (event.event === "token") {
          if (mode === "artifact") return;
          setPhase("");
          streamingTextRef.current += event.data.text;
          setStreamingText(streamingTextRef.current);
        } else if (event.event === "error") {
          setError(event.data.detail);
        } else if (event.event === "artifact") {
          pendingArtifact = event.data;
          void openArtifact(event.data.id);
        } else if (event.event === "done") {
          setContextRemaining(event.data.usage.context_remaining);
          if (mode === "artifact") {
            appendAssistantMessage(
              sessionId!,
              event.data.message_id,
              pendingArtifact
                ? `Created **${pendingArtifact.title}**. Open the artifact panel to preview.`
                : "Created artifact. Open the panel to preview.",
              event.data.citations?.length ? event.data.citations : streamingCitationsRef.current,
              mode,
              pendingArtifact
                ? {
                    artifact_id: pendingArtifact.id,
                    artifact_title: pendingArtifact.title,
                    artifact_format: pendingArtifact.format,
                  }
                : event.data.artifact_id
                  ? { artifact_id: event.data.artifact_id }
                  : undefined,
            );
            resetStreamingState();
            finalized = true;
          } else {
            finalizeStreamingResponse(
              sessionId!,
              event.data.message_id,
              mode,
              event.data.citations?.length ? event.data.citations : undefined,
            );
            finalized = true;
          }
        }
      }, abort.signal);

      if (isCurrent() && !finalized && mode !== "artifact" && streamingTextRef.current.trim()) {
        finalizeStreamingResponse(sessionId, `local-${Date.now()}`, mode);
        finalized = true;
      }

      if (isCurrent() && (finalized || streamResult === "done" || streamResult === "closed")) {
        setBusy(false);
      }

      const refetchSessionId = sessionId;
      void (async () => {
        try {
          const persisted = await api.messages(refetchSessionId);
          const artifacts = await api.artifacts(refetchSessionId);
          // Only apply if the user is still viewing this session.
          if (activeIdRef.current === refetchSessionId) {
            setMessages((local) => reconcileMessages(persisted, local));
            setSessionArtifacts(artifacts);
          }
          await loadSessions();
        } catch {
          // keep locally finalized assistant + citations if refetch fails
        }
      })();
    } catch (reason) {
      if (reason instanceof DOMException && reason.name === "AbortError") {
        // A session switch already preserved any partial answer; nothing else to do.
        if (isCurrent() && sessionId && streamingTextRef.current.trim()) {
          finalizeStreamingResponse(sessionId, `local-${Date.now()}`, mode);
        }
        return;
      }
      if (isCurrent()) {
        setError(reason instanceof Error ? reason.message : "Unable to send message");
        setMessages((items) => items.filter((item) => !item.id.startsWith("optimistic-")));
      }
    } finally {
      window.clearInterval(idleTimer);
      // Only tear down shared state if this run still owns the active stream.
      if (isCurrent()) {
        streamAbortRef.current = null;
        setBusy(false);
        resetStreamingState();
      }
    }
  }

  async function logout() {
    await api.logout();
    setUser(null);
    setSessions([]);
    setMessages([]);
  }

  async function switchProvider(provider: "llamacpp" | "anthropic") {
    if (!user || user.llm_provider === provider) return;
    setProviderBusy(true);
    setError("");
    try {
      const profile = await api.updateLlmProvider(provider);
      setUser(profile);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Unable to switch provider");
    } finally {
      setProviderBusy(false);
    }
  }

  const providerOptions = config?.llm_providers ?? [];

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
    <div className={`app-shell ${artifact ? "with-artifact" : ""} ${sidebarCollapsed ? "sidebar-collapsed" : ""}`}>
      <Sidebar
        user={user}
        sessions={sessions}
        activeId={activeId}
        collapsed={sidebarCollapsed}
        onToggleCollapse={() => setSidebarCollapsed((value) => !value)}
        onCreate={startNewSession}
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
            {user && providerOptions.length > 0 && (
              <ProviderToggle
                user={user}
                options={providerOptions}
                busy={providerBusy || busy}
                onChange={switchProvider}
              />
            )}
            <div className={`provider-badge ${config?.rag_ready ? "ready" : ""}`} title={user?.llm_model}>
              <Radio size={13} />
              <span>{user?.llm_model || config?.llm_model || "model"}</span>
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
        {!backendOnline && (
          <div className="offline-banner chat-offline">
            API unreachable — check that the backend is running on port 8000.
          </div>
        )}
        {error && <div className="error-banner chat-error">{error}</div>}

        <ChatThread
          messages={messages}
          streamingText={streamingSessionId === activeId ? streamingText : ""}
          streamingCitations={streamingSessionId === activeId ? streamingCitations : []}
          phase={streamingSessionId === activeId ? phase : ""}
          isReceivingStream={streamingSessionId === activeId && isReceivingStream}
          streamingMode={streamingSessionId === activeId ? streamingModeRef.current : "chat"}
          onSuggestion={(prompt) => send(prompt, prompt.includes("Ship 30") ? "ship30" : "chat")}
          onOpenArtifact={openArtifact}
        />
        <Composer disabled={busy} contextRemaining={contextRemaining} onSend={send} />
      </main>
      {artifact && <ArtifactPanel artifact={artifact} onClose={() => setArtifact(null)} />}
    </div>
  );
}
