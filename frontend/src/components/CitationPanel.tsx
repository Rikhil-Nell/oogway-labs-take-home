import { useEffect, useState } from "react";
import { BookOpen, ChevronRight } from "lucide-react";
import type { Citation } from "@/lib/api";
import CitationChip from "./CitationChip";

type Props = {
  citations: Citation[];
  /** When true, panel opens automatically (e.g. answer finished). */
  autoOpen?: boolean;
};

export default function CitationPanel({ citations, autoOpen = false }: Props) {
  const [open, setOpen] = useState(autoOpen);

  useEffect(() => {
    if (autoOpen) setOpen(true);
  }, [autoOpen]);

  if (!citations.length) return null;

  return (
    <div className="citations-panel">
      <button
        type="button"
        className="citations-toggle"
        aria-expanded={open}
        onClick={() => setOpen((value) => !value)}
      >
        <ChevronRight size={14} className={`citations-chevron ${open ? "open" : ""}`} />
        <BookOpen size={13} />
        <span>
          {citations.length} source{citations.length > 1 ? "s" : ""}
        </span>
      </button>
      {open && (
        <div className="citation-rail">
          {citations.map((citation, index) => (
            <CitationChip key={citation.chunk_id} citation={citation} index={index} />
          ))}
        </div>
      )}
    </div>
  );
}
