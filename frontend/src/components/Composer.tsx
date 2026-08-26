import { KeyboardEvent, useState } from "react";
import { FileText, Send, Sparkles } from "lucide-react";

type Mode = "chat" | "ship30" | "artifact";
type Props = {
  disabled: boolean;
  contextRemaining?: number;
  initialPrompt?: string;
  onSend: (content: string, mode: Mode) => void;
};

export default function Composer({ disabled, contextRemaining, initialPrompt = "", onSend }: Props) {
  const [content, setContent] = useState(initialPrompt);
  const [mode, setMode] = useState<Mode>("chat");

  function send() {
    if (!content.trim() || disabled) return;
    onSend(content.trim(), mode);
    setContent("");
    setMode("chat");
  }

  function keyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      send();
    }
  }

  return (
    <div className="composer-wrap">
      <div className="mode-row">
        <button className={mode === "ship30" ? "selected" : ""} onClick={() => setMode(mode === "ship30" ? "chat" : "ship30")}>
          <Sparkles size={14} /> Ship 30 essay
        </button>
        <button className={mode === "artifact" ? "selected" : ""} onClick={() => setMode(mode === "artifact" ? "chat" : "artifact")}>
          <FileText size={14} /> Create artifact
        </button>
      </div>
      <div className="composer">
        <textarea
          aria-label="Message"
          disabled={disabled}
          placeholder={
            disabled
              ? "Wait for this response to finish…"
              : mode === "artifact"
                ? "Describe the checklist, brief, or visual to create…"
                : mode === "ship30"
                  ? "What Ship 30 essay should Lenny draft?"
                  : "Ask about product, growth, or an episode…"
          }
          rows={1}
          value={content}
          onChange={(event) => setContent(event.target.value)}
          onKeyDown={keyDown}
        />
        <button aria-label="Send" disabled={disabled || !content.trim()} onClick={send}>
          <Send size={17} />
        </button>
      </div>
      <p className="composer-hint">
        Enter to send · Shift + Enter for a new line · Answers cite transcript evidence
        {contextRemaining !== undefined && ` · ~${contextRemaining.toLocaleString()} context tokens free`}
      </p>
    </div>
  );
}
