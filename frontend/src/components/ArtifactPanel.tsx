import { useMemo, useState } from "react";
import DOMPurify from "dompurify";
import ReactMarkdown from "react-markdown";
import { Code2, Eye, X } from "lucide-react";
import type { Artifact } from "@/lib/api";

export default function ArtifactPanel({
  artifact,
  onClose,
}: {
  artifact: Artifact;
  onClose: () => void;
}) {
  const [tab, setTab] = useState<"preview" | "source">("preview");
  const sanitized = useMemo(
    () => (artifact.format === "html" ? DOMPurify.sanitize(artifact.content) : ""),
    [artifact],
  );

  return (
    <aside className="artifact-panel">
      <header>
        <div>
          <p className="eyebrow">Artifact</p>
          <h2>{artifact.title}</h2>
        </div>
        <button aria-label="Close artifact" onClick={onClose}><X size={18} /></button>
      </header>
      <div className="artifact-tabs">
        <button className={tab === "preview" ? "active" : ""} onClick={() => setTab("preview")}>
          <Eye size={14} /> Preview
        </button>
        <button className={tab === "source" ? "active" : ""} onClick={() => setTab("source")}>
          <Code2 size={14} /> Source
        </button>
      </div>
      <div className="artifact-content">
        {tab === "source" ? (
          <pre>{artifact.content}</pre>
        ) : artifact.format === "html" ? (
          <iframe title={artifact.title} sandbox="" srcDoc={sanitized} />
        ) : (
          <ReactMarkdown>{artifact.content}</ReactMarkdown>
        )}
      </div>
    </aside>
  );
}
