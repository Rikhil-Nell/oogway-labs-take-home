import { FileText } from "lucide-react";

type Props = {
  title: string;
  format: string;
  onOpen: () => void;
};

export default function ArtifactCard({ title, format, onOpen }: Props) {
  const label = format === "html" ? "Visual HTML" : "Markdown";

  return (
    <button type="button" className="artifact-card" onClick={onOpen}>
      <div className="artifact-card-icon">
        <FileText size={18} />
      </div>
      <div className="artifact-card-body">
        <span className="eyebrow">Artifact · {label}</span>
        <strong>{title}</strong>
        <span className="artifact-card-action">Open in panel →</span>
      </div>
    </button>
  );
}
