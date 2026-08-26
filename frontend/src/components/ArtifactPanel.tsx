import { useMemo, useState } from "react";
import DOMPurify from "dompurify";
import MarkdownContent from "./MarkdownContent";
import { Code2, Eye, X } from "lucide-react";
import type { Artifact } from "@/lib/api";

// Wrap a sanitized HTML fragment in a Tailwind + dark-theme document so the model
// can compose polished layouts with utility classes instead of hand-written CSS.
function artifactDocument(fragment: string): string {
  return `<!doctype html>
<html class="dark">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<script src="https://cdn.tailwindcss.com"></script>
<script>
  tailwind.config = {
    darkMode: "class",
    theme: {
      extend: {
        fontFamily: {
          sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
          serif: ['"Instrument Serif"', "Georgia", "serif"],
        },
      },
    },
  };
</script>
<style>
  html, body { margin: 0; }
  body {
    background: #0f0b0d;
    color: #e7e2e4;
    font-family: Inter, ui-sans-serif, system-ui, sans-serif;
    -webkit-font-smoothing: antialiased;
  }
  ::selection { background: rgba(239, 68, 68, 0.3); }
  a { color: #fb7185; }
  ::-webkit-scrollbar { width: 10px; height: 10px; }
  ::-webkit-scrollbar-thumb { background: #241a1d; border-radius: 8px; }
</style>
</head>
<body>
<main class="mx-auto max-w-3xl px-6 py-10">
${fragment}
</main>
</body>
</html>`;
}

export default function ArtifactPanel({
  artifact,
  onClose,
}: {
  artifact: Artifact;
  onClose: () => void;
}) {
  const [tab, setTab] = useState<"preview" | "source">("preview");
  const srcDoc = useMemo(() => {
    if (artifact.format !== "html") return "";
    const fragment = DOMPurify.sanitize(artifact.content, { USE_PROFILES: { html: true } });
    return artifactDocument(fragment);
  }, [artifact]);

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
          <iframe title={artifact.title} sandbox="allow-scripts" srcDoc={srcDoc} />
        ) : (
          <MarkdownContent>{artifact.content}</MarkdownContent>
        )}
      </div>
    </aside>
  );
}
