import { useEffect, useRef } from "react";
import ReactMarkdown from "react-markdown";
import { BookOpen, LoaderCircle, Sparkles } from "lucide-react";
import type { Message } from "@/lib/api";
import CitationChip from "./CitationChip";
import SpotlightCard from "./SpotlightCard";

type Props = {
  messages: Message[];
  streamingText: string;
  phase: string;
  onSuggestion: (prompt: string) => void;
};

const prompts = [
  "How do Lenny's guests approach product-led growth?",
  "What are the most practical retention frameworks?",
  "Draft a Ship 30 essay about excellent onboarding.",
];

export default function ChatThread({ messages, streamingText, phase, onSuggestion }: Props) {
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => bottom.current?.scrollIntoView({ behavior: "smooth" }), [
    messages,
    streamingText,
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
      {messages.map((message) => (
        <article className={`message ${message.role}`} key={message.id}>
          <div className="message-role">{message.role === "assistant" ? "Lenny" : "You"}</div>
          <div className="message-body">
            {message.role === "assistant" ? (
              <ReactMarkdown>{message.content}</ReactMarkdown>
            ) : (
              <p>{message.content}</p>
            )}
          </div>
          {!!message.citations?.length && (
            <div className="citations">
              {message.citations.map((citation, index) => (
                <CitationChip key={citation.chunk_id} citation={citation} index={index} />
              ))}
            </div>
          )}
        </article>
      ))}

      {(streamingText || phase) && (
        <article className="message assistant streaming">
          <div className="message-role">Lenny</div>
          <div className="message-body">
            {streamingText ? (
              <ReactMarkdown>{streamingText}</ReactMarkdown>
            ) : (
              <p className="phase"><LoaderCircle className="spin" size={16} /> {phase}</p>
            )}
            <span className="cursor" />
          </div>
        </article>
      )}
      <div ref={bottom} />
    </div>
  );
}
