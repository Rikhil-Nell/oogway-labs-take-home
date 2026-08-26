import { useState } from "react";
import { ExternalLink, Quote } from "lucide-react";
import type { Citation } from "@/lib/api";

export default function CitationChip({ citation, index }: { citation: Citation; index: number }) {
  const [open, setOpen] = useState(false);
  return (
    <div className={`citation ${open ? "open" : ""}`}>
      <button aria-expanded={open} onClick={() => setOpen((value) => !value)}>
        <span>{index + 1}</span>
        {citation.guest}
      </button>
      {open && (
        <div className="citation-detail">
          <div><Quote size={14} /> <strong>{citation.title}</strong></div>
          <p>{citation.excerpt}</p>
          {citation.youtube_url && (
            <a href={citation.youtube_url} target="_blank" rel="noreferrer">
              Open episode <ExternalLink size={13} />
            </a>
          )}
        </div>
      )}
    </div>
  );
}
