import { ExternalLink } from "lucide-react";
import type { Citation } from "@/lib/api";

export default function CitationChip({ citation, index }: { citation: Citation; index: number }) {
  return (
    <article className="citation-card">
      <header>
        <span className="citation-index">{index + 1}</span>
        <div className="citation-meta">
          <strong>{citation.guest || "Lenny's Podcast"}</strong>
          <span title={citation.title}>{citation.title}</span>
        </div>
      </header>
      <p className="citation-excerpt">{citation.excerpt}</p>
      {citation.youtube_url && (
        <a href={citation.youtube_url} target="_blank" rel="noreferrer">
          Open episode <ExternalLink size={12} />
        </a>
      )}
    </article>
  );
}
