import { useEffect, useRef } from "react";
import { BookOpen, LoaderCircle, Sparkles } from "lucide-react";
import type { Citation, Message } from "@/lib/api";
import CitationPanel from "./CitationPanel";
import ArtifactCard from "./ArtifactCard";
import MarkdownContent from "./MarkdownContent";
import SpotlightCard from "./SpotlightCard";

type Props = {
  messages: Message[];
  streamingText: string;
  streamingCitations: Citation[];
  phase: string;
  isReceivingStream: boolean;
  streamingMode?: "chat" | "ship30" | "artifact";
  onSuggestion: (prompt: string) => void;
  onOpenArtifact: (artifactId: string) => void;
};

const prompts = [
  "How do Lenny's guests approach product-led growth?",
  "What are the most practical retention frameworks?",
  "Draft a Ship 30 essay about excellent onboarding.",
];

function artifactMeta(message: Message) {
  const artifactId = message.metadata?.artifact_id;
  if (typeof artifactId !== "string") return null;
  const title = message.metadata?.artifact_title;
  const format = message.metadata?.artifact_format;
  return {
    id: artifactId,
    title: typeof title === "string" ? title : "Artifact",
    format: typeof format === "string" ? format : "html",
  };
}

export default function ChatThread({
  messages,
  streamingText,
  streamingCitations,
  phase,
  isReceivingStream,
  streamingMode = "chat",
  onSuggestion,
  onOpenArtifact,
}: Props) {
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => bottom.current?.scrollIntoView({ behavior: "smooth" }), [
    messages,
    streamingText,
    streamingCitations,
    phase,
  ]);

  if (!messages.length && !streamingText) {
    return (
      <div className="empty-state">
        <div className="empty-icon"><BookOpen size={25} /></div>
        <p className="eyebrow">Grounded in every transcript</p>
        <h2>What are you trying to understand?</h2>
        <p>Ask a product question, compare guest perspectives, or create something useful.</p>
        <div className="suggestion-grid">
          {prompts.map((prompt) => (
            <SpotlightCard className="suggestion" key={prompt}>
              <button onClick={() => onSuggestion(prompt)}>
                <Sparkles size={15} /> {prompt}
              </button>
            </SpotlightCard>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="thread" aria-live="polite">
      {messages.map((message) => {
        const artifact = message.role === "assistant" ? artifactMeta(message) : null;
        return (
        <article className={`message ${message.role}`} key={message.id}>
          <div className="message-role">{message.role === "assistant" ? "Lenny" : "You"}</div>
          <div className="message-body">
            {message.role === "assistant" ? (
              artifact ? (
                <ArtifactCard
                  title={artifact.title}
                  format={artifact.format}
                  onOpen={() => onOpenArtifact(artifact.id)}
                />
              ) : (
                <MarkdownContent>{message.content}</MarkdownContent>
              )
            ) : (
              <p>{message.content}</p>
            )}
          </div>
          {!!message.citations?.length && (
            <CitationPanel citations={message.citations} autoOpen />
          )}
        </article>
        );
      })}

      {(isReceivingStream && (streamingText || phase || streamingCitations.length > 0)) && (
        <article className="message assistant streaming">
          <div className="message-role">Lenny</div>
          {!!streamingCitations.length && (
            <CitationPanel citations={streamingCitations} autoOpen={false} />
          )}
          <div className="message-body">
            {streamingMode === "artifact" ? (
              phase ? (
                <p className="phase"><LoaderCircle className="spin" size={16} /> {phase}</p>
              ) : (
                <p className="phase"><LoaderCircle className="spin" size={16} /> Creating artifact…</p>
              )
            ) : streamingText ? (
              <MarkdownContent>{streamingText}</MarkdownContent>
            ) : phase ? (
              <p className="phase"><LoaderCircle className="spin" size={16} /> {phase}</p>
            ) : null}
            {isReceivingStream && streamingText && streamingMode !== "artifact" ? <span className="cursor" /> : null}
          </div>
        </article>
      )}
      <div ref={bottom} />
    </div>
  );
}
