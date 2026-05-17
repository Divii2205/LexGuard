import { useEffect, useMemo, useRef, useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";
import "react-pdf/dist/Page/TextLayer.css";
import "react-pdf/dist/Page/AnnotationLayer.css";

import { cn } from "@/lib/utils";
import type { Clause } from "@/types/api";

// Resolve the pdfjs worker via Vite's ?url so the version always matches the
// installed pdfjs-dist (a mismatch silently breaks rendering).
import workerSrc from "pdfjs-dist/build/pdf.worker.min.mjs?url";
pdfjs.GlobalWorkerOptions.workerSrc = workerSrc;

interface PdfViewerProps {
  file: File;
  clauses: Clause[];
  activeClauseId: string | null;
  onClauseClick: (clauseId: string) => void;
}

export function PdfViewer({
  file,
  clauses,
  activeClauseId,
  onClauseClick,
}: PdfViewerProps) {
  const [numPages, setNumPages] = useState<number | null>(null);
  const [loadError, setLoadError] = useState<string | null>(null);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const pageRefs = useRef<Map<number, HTMLDivElement>>(new Map());

  // Stabilize the file prop. Without the memo, every parent re-render would
  // cause <Document> to reload the file.
  const fileProp = useMemo(() => ({ url: URL.createObjectURL(file) }), [file]);
  useEffect(() => () => URL.revokeObjectURL(fileProp.url), [fileProp]);

  // Index clauses by page for O(1) lookup during text rendering.
  const byPage = useMemo(() => {
    const map = new Map<number, Clause[]>();
    for (const c of clauses) {
      const page = c.citation.page;
      if (!map.has(page)) map.set(page, []);
      map.get(page)!.push(c);
    }
    return map;
  }, [clauses]);

  // When the active clause changes from outside, scroll its page into view.
  useEffect(() => {
    if (!activeClauseId) return;
    const clause = clauses.find((c) => c.id === activeClauseId);
    if (!clause) return;
    const node = pageRefs.current.get(clause.citation.page);
    node?.scrollIntoView({ behavior: "smooth", block: "start" });
  }, [activeClauseId, clauses]);

  // Delegate clicks from the text-layer <mark> spans (innerHTML, so React
  // event handlers attached to those nodes wouldn't fire).
  const handleClick = (e: React.MouseEvent<HTMLDivElement>) => {
    const target = (e.target as HTMLElement).closest("[data-clause-id]");
    if (!target) return;
    const id = target.getAttribute("data-clause-id");
    if (id) onClauseClick(id);
  };

  const renderTextWithHighlights = (
    text: string,
    pageNumber: number,
  ): string => {
    const onThisPage = byPage.get(pageNumber) ?? [];
    if (onThisPage.length === 0) return escapeHtml(text);

    let result = escapeHtml(text);
    for (const c of onThisPage) {
      const escapedQuote = escapeHtml(c.citation.quote);
      const idx = result.indexOf(escapedQuote);
      if (idx < 0) continue;
      const isActive = c.id === activeClauseId;
      const cls = isActive
        ? "lex-highlight lex-highlight--active"
        : "lex-highlight";
      result =
        result.slice(0, idx) +
        `<mark class="${cls}" data-clause-id="${c.id}" title="${escapeHtml(c.heading ?? c.type)}">` +
        escapedQuote +
        "</mark>" +
        result.slice(idx + escapedQuote.length);
    }
    return result;
  };

  if (loadError) {
    return (
      <div className="rounded-xl border border-[var(--color-destructive)] bg-[var(--color-destructive)]/10 p-4 text-sm text-[var(--color-destructive)]">
        Could not render PDF: {loadError}
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      onClick={handleClick}
      className="overflow-y-auto rounded-xl border border-[var(--color-border)] bg-[var(--color-card)]"
      style={{ maxHeight: "calc(100vh - 12rem)" }}
    >
      <Document
        file={fileProp}
        onLoadSuccess={({ numPages }) => {
          setNumPages(numPages);
          setLoadError(null);
        }}
        onLoadError={(err) => setLoadError(err.message)}
        loading={
          <div className="p-6 text-sm text-[var(--color-muted-foreground)]">
            Loading PDF…
          </div>
        }
        error={
          <div className="p-6 text-sm text-[var(--color-destructive)]">
            Failed to load PDF.
          </div>
        }
      >
        {numPages
          ? Array.from({ length: numPages }, (_, i) => i + 1).map((pageNum) => (
              <div
                key={pageNum}
                ref={(el) => {
                  if (el) pageRefs.current.set(pageNum, el);
                  else pageRefs.current.delete(pageNum);
                }}
                className={cn(
                  "border-b border-[var(--color-border)] last:border-b-0",
                )}
              >
                <div className="px-3 py-2 text-xs text-[var(--color-muted-foreground)]">
                  Page {pageNum}
                </div>
                <Page
                  pageNumber={pageNum}
                  width={680}
                  renderAnnotationLayer={false}
                  customTextRenderer={({ str }) =>
                    renderTextWithHighlights(str, pageNum)
                  }
                />
              </div>
            ))
          : null}
      </Document>
    </div>
  );
}

function escapeHtml(s: string): string {
  return s
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}
