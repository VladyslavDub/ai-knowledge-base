import { Fragment, type ReactNode } from "react";
import type { Citation } from "../../api/types";

/**
 * Renders an assistant answer: paragraphs, simple "-"/"1." lists, **bold**, and [n] citation
 * markers as buttons that open the cited fragment. No HTML from the model is ever rendered.
 */
export function AnswerText({
  content,
  citations,
  activeNumber,
  onCite,
}: {
  content: string;
  citations: Citation[];
  activeNumber?: number | null;
  onCite: (number: number) => void;
}) {
  const known = new Set(citations.map((c) => c.number));
  const blocks = toBlocks(content);

  const inline = (text: string, keyPrefix: string): ReactNode[] =>
    text.split(/(\[\d+\]|\*\*[^*]+\*\*)/g).map((part, i) => {
      const key = `${keyPrefix}-${i}`;
      const cite = /^\[(\d+)\]$/.exec(part);
      if (cite) {
        const number = Number(cite[1]);
        if (!known.has(number)) return null;
        const citation = citations.find((c) => c.number === number)!;
        return (
          <button
            key={key}
            type="button"
            className={`cite ${activeNumber === number ? "cite--active" : ""}`}
            aria-label={`Source ${number}: ${citation.document_title}${citation.page_number ? `, page ${citation.page_number}` : ""}`}
            aria-pressed={activeNumber === number}
            onClick={() => onCite(number)}
          >
            {number}
          </button>
        );
      }
      const bold = /^\*\*([^*]+)\*\*$/.exec(part);
      if (bold) return <strong key={key}>{bold[1]}</strong>;
      return <Fragment key={key}>{part}</Fragment>;
    });

  return (
    <div className="answer-text">
      {blocks.map((block, i) =>
        block.type === "p" ? (
          <p key={i}>{inline(block.lines.join(" "), `p${i}`)}</p>
        ) : block.type === "ul" ? (
          <ul key={i}>
            {block.lines.map((line, j) => (
              <li key={j}>{inline(line, `u${i}-${j}`)}</li>
            ))}
          </ul>
        ) : (
          <ol key={i}>
            {block.lines.map((line, j) => (
              <li key={j}>{inline(line, `o${i}-${j}`)}</li>
            ))}
          </ol>
        ),
      )}
    </div>
  );
}

type Block = { type: "p" | "ul" | "ol"; lines: string[] };

function toBlocks(content: string): Block[] {
  const blocks: Block[] = [];
  for (const raw of content.split("\n")) {
    const line = raw.trim();
    if (!line) {
      blocks.push({ type: "p", lines: [] });
      continue;
    }
    const bullet = /^[-*•]\s+(.*)$/.exec(line);
    const numbered = /^\d+[.)]\s+(.*)$/.exec(line);
    const type = bullet ? "ul" : numbered ? "ol" : "p";
    const text = bullet?.[1] ?? numbered?.[1] ?? line.replace(/^#+\s+/, "");
    const last = blocks[blocks.length - 1];
    if (last && last.type === type && (type !== "p" || last.lines.length)) last.lines.push(text);
    else blocks.push({ type, lines: [text] });
  }
  return blocks.filter((b) => b.lines.length);
}
