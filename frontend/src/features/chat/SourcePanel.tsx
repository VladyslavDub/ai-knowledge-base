import { useEffect, useRef } from "react";
import { FileText, X } from "lucide-react";
import type { Citation } from "../../api/types";
import { IconButton } from "../../components/ui";

/** Side panel with the exact fragment a citation points to. */
export function SourcePanel({
  citations,
  activeNumber,
  onSelect,
  onClose,
}: {
  citations: Citation[];
  activeNumber: number;
  onSelect: (number: number) => void;
  onClose: () => void;
}) {
  const citation = citations.find((c) => c.number === activeNumber) ?? citations[0];
  const headingRef = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    headingRef.current?.focus();
  }, [activeNumber]);

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => event.key === "Escape" && onClose();
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  if (!citation) return null;

  return (
    <aside className="source" aria-labelledby="source-title">
      <header className="source__head">
        <span className="cite cite--static cite--lg" aria-hidden>
          {citation.number}
        </span>
        <h2 id="source-title" className="source__title" tabIndex={-1} ref={headingRef}>
          Source {citation.number}
        </h2>
        <IconButton label="Close source" onClick={onClose}>
          <X size={18} />
        </IconButton>
      </header>

      <div className="source__body">
        <div className="source__doc">
          <FileText size={18} aria-hidden />
          <div>
            <p className="source__doc-title">{citation.document_title}</p>
            <p className="source__doc-meta">
              {citation.page_number ? `Page ${citation.page_number}` : "Text document"}
              {citation.document_id === null && " (document deleted)"}
            </p>
          </div>
        </div>

        <figure className="source__quote">
          <blockquote className="source-text">
            <mark>{citation.text}</mark>
          </blockquote>
          <figcaption className="source__match">
            <span className="match-bar" aria-hidden>
              <span style={{ width: `${Math.round(Math.max(0, Math.min(1, citation.score)) * 100)}%` }} />
            </span>
            Similarity to your question: {Math.round(citation.score * 100)}%
          </figcaption>
        </figure>

        {citations.length > 1 && (
          <nav className="source__others" aria-label="Other sources in this answer">
            <p className="source__others-title">All sources in this answer</p>
            <ul>
              {citations.map((c) => (
                <li key={c.number}>
                  <button
                    type="button"
                    className="source-link"
                    aria-current={c.number === citation.number || undefined}
                    onClick={() => onSelect(c.number)}
                  >
                    <span className="cite cite--static" aria-hidden>
                      {c.number}
                    </span>
                    <span className="source-link__title">{c.document_title}</span>
                    {c.page_number && <span className="source-link__page">p. {c.page_number}</span>}
                  </button>
                </li>
              ))}
            </ul>
          </nav>
        )}
      </div>
    </aside>
  );
}
