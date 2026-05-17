import { useCallback, useEffect, useRef, useState } from "react";
import { ShieldAlert } from "lucide-react";

import { FileUpload } from "@/components/FileUpload";
import { PdfViewer } from "@/components/PdfViewer";
import { cn } from "@/lib/utils";
import type { AnalyzeResponse, Clause, SeverityLevel } from "@/types/api";

const SEVERITY_STYLES: Record<SeverityLevel, string> = {
  critical: "bg-[var(--color-severity-critical)] text-white",
  high: "bg-[var(--color-severity-high)] text-white",
  medium: "bg-[var(--color-severity-medium)] text-black",
  low: "bg-[var(--color-severity-low)] text-black",
  info: "bg-[var(--color-severity-info)] text-white",
};

export default function App() {
  const [report, setReport] = useState<AnalyzeResponse | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [activeClauseId, setActiveClauseId] = useState<string | null>(null);
  const clauseCardRefs = useRef<Map<string, HTMLElement>>(new Map());

  const isPdf =
    !!file &&
    (file.type === "application/pdf" || /\.pdf$/i.test(file.name));

  const handleAnalyzed = useCallback((r: AnalyzeResponse, f: File) => {
    setReport(r);
    setFile(f);
    setActiveClauseId(null);
  }, []);

  // When the active clause changes, scroll the matching card into view.
  useEffect(() => {
    if (!activeClauseId) return;
    const node = clauseCardRefs.current.get(activeClauseId);
    node?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [activeClauseId]);

  return (
    <div className="min-h-full bg-[var(--color-background)] text-[var(--color-foreground)]">
      <header className="border-b border-[var(--color-border)]">
        <div className="mx-auto flex max-w-7xl items-center gap-3 px-6 py-5">
          <ShieldAlert className="h-7 w-7 text-[var(--color-primary)]" />
          <div>
            <h1 className="text-xl font-semibold tracking-tight">LexGuard</h1>
            <p className="text-xs text-[var(--color-muted-foreground)]">
              AI Rights &amp; Contract Intelligence — step 4 (PDF highlights)
            </p>
          </div>
        </div>
      </header>

      <main className="mx-auto flex max-w-7xl flex-col gap-8 px-6 py-10">
        {!report ? (
          <section>
            <h2 className="mb-2 text-lg font-semibold">Upload a contract</h2>
            <p className="mb-4 text-sm text-[var(--color-muted-foreground)]">
              Drop a PDF. Clauses are extracted with Gemini and rendered inline
              with clickable, citation-anchored highlights.
            </p>
            <FileUpload onAnalyzed={handleAnalyzed} />
          </section>
        ) : (
          <>
            <section className="rounded-xl border border-[var(--color-border)] bg-[var(--color-card)] p-5">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold">
                    {report.document.filename}
                  </h2>
                  <p className="text-xs text-[var(--color-muted-foreground)]">
                    {report.document.page_count} pages ·{" "}
                    {report.document.word_count} words · sha256{" "}
                    {report.document.sha256.slice(0, 12)}…
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <SeverityBadge severity={report.overall_severity} />
                  <button
                    type="button"
                    onClick={() => {
                      setReport(null);
                      setFile(null);
                      setActiveClauseId(null);
                    }}
                    className="text-xs text-[var(--color-muted-foreground)] underline-offset-4 hover:underline"
                  >
                    Analyze another file
                  </button>
                </div>
              </div>
              <p className="mt-4 text-sm leading-relaxed">{report.summary}</p>
            </section>

            <section
              className={cn(
                "grid gap-6",
                isPdf ? "lg:grid-cols-[minmax(0,1fr)_minmax(0,420px)]" : "",
              )}
            >
              {isPdf && file ? (
                <PdfViewer
                  file={file}
                  clauses={report.clauses}
                  activeClauseId={activeClauseId}
                  onClauseClick={setActiveClauseId}
                />
              ) : (
                <div className="rounded-xl border border-dashed border-[var(--color-border)] p-4 text-sm text-[var(--color-muted-foreground)]">
                  Inline PDF preview is only shown for .pdf uploads. Citations
                  on the right still link to page numbers in the source
                  document.
                </div>
              )}

              <div className="space-y-4 lg:overflow-y-auto lg:pr-2" style={{ maxHeight: "calc(100vh - 12rem)" }}>
                <h3 className="text-base font-semibold">
                  Flagged clauses ({report.clauses.length})
                </h3>
                {report.clauses.map((c) => (
                  <ClauseCard
                    key={c.id}
                    clause={c}
                    active={c.id === activeClauseId}
                    onActivate={() => setActiveClauseId(c.id)}
                    cardRef={(el) => {
                      if (el) clauseCardRefs.current.set(c.id, el);
                      else clauseCardRefs.current.delete(c.id);
                    }}
                  />
                ))}
              </div>
            </section>
          </>
        )}

        <footer className="pt-8 text-center text-xs text-[var(--color-muted-foreground)]">
          LexGuard is an analysis tool, not a substitute for legal advice.
        </footer>
      </main>
    </div>
  );
}

function ClauseCard({
  clause,
  active,
  onActivate,
  cardRef,
}: {
  clause: Clause;
  active: boolean;
  onActivate: () => void;
  cardRef: (el: HTMLElement | null) => void;
}) {
  return (
    <article
      ref={cardRef}
      onClick={onActivate}
      className={cn(
        "cursor-pointer rounded-xl border bg-[var(--color-card)] p-5 transition-shadow",
        active
          ? "border-[var(--color-primary)] shadow-md ring-2 ring-[var(--color-primary)]/30"
          : "border-[var(--color-border)] hover:border-[var(--color-primary)]/40",
      )}
    >
      <div className="mb-2 flex items-center justify-between gap-3">
        <div>
          <p className="text-xs uppercase tracking-wide text-[var(--color-muted-foreground)]">
            {clause.type.replaceAll("_", " ")}
          </p>
          <h4 className="text-base font-semibold">
            {clause.heading ?? "Untitled clause"}
          </h4>
        </div>
        {clause.risks[0] ? (
          <SeverityBadge severity={clause.risks[0].severity} />
        ) : null}
      </div>
      <blockquote className="mb-3 border-l-2 border-[var(--color-border)] pl-3 text-sm italic text-[var(--color-muted-foreground)]">
        {clause.text}
      </blockquote>
      <p className="mb-3 text-xs text-[var(--color-muted-foreground)]">
        Page {clause.citation.page} · cited:{" "}
        <span className="italic">“{clause.citation.quote}”</span>
      </p>
      {clause.risks.length === 0 ? (
        <p className="rounded-md border border-dashed border-[var(--color-border)] px-3 py-2 text-xs text-[var(--color-muted-foreground)]">
          Risk analysis pending — lawyer / adversary / consequence agents run
          in step 5.
        </p>
      ) : (
        clause.risks.map((r) => (
          <div key={r.id} className="space-y-2 text-sm">
            <p className="font-medium">{r.title}</p>
            <p className="text-[var(--color-muted-foreground)]">
              {r.plain_language}
            </p>
            {r.consequences.length ? (
              <ul className="list-disc space-y-1 pl-5 text-xs text-[var(--color-muted-foreground)]">
                {r.consequences.map((s, i) => (
                  <li key={i}>
                    <span className="font-semibold text-[var(--color-foreground)]">
                      {s.trigger}
                    </span>{" "}
                    — {s.impact}
                    {s.estimated_cost ? ` (${s.estimated_cost})` : ""}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ))
      )}
    </article>
  );
}

function SeverityBadge({ severity }: { severity: SeverityLevel }) {
  return (
    <span
      className={cn(
        "rounded-full px-2.5 py-0.5 text-xs font-semibold uppercase tracking-wide",
        SEVERITY_STYLES[severity],
      )}
    >
      {severity}
    </span>
  );
}
