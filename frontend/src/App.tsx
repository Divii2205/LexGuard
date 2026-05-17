import { useState } from "react";
import { ShieldAlert } from "lucide-react";

import { FileUpload } from "@/components/FileUpload";
import { cn } from "@/lib/utils";
import type { AnalyzeResponse, SeverityLevel } from "@/types/api";

const SEVERITY_STYLES: Record<SeverityLevel, string> = {
  critical: "bg-[var(--color-severity-critical)] text-white",
  high: "bg-[var(--color-severity-high)] text-white",
  medium: "bg-[var(--color-severity-medium)] text-black",
  low: "bg-[var(--color-severity-low)] text-black",
  info: "bg-[var(--color-severity-info)] text-white",
};

export default function App() {
  const [report, setReport] = useState<AnalyzeResponse | null>(null);

  return (
    <div className="min-h-full bg-[var(--color-background)] text-[var(--color-foreground)]">
      <header className="border-b border-[var(--color-border)]">
        <div className="mx-auto flex max-w-5xl items-center gap-3 px-6 py-5">
          <ShieldAlert className="h-7 w-7 text-[var(--color-primary)]" />
          <div>
            <h1 className="text-xl font-semibold tracking-tight">LexGuard</h1>
            <p className="text-xs text-[var(--color-muted-foreground)]">
              AI Rights &amp; Contract Intelligence — step 1 scaffold
            </p>
          </div>
        </div>
      </header>

      <main className="mx-auto flex max-w-5xl flex-col gap-8 px-6 py-10">
        <section>
          <h2 className="mb-2 text-lg font-semibold">Upload a contract</h2>
          <p className="mb-4 text-sm text-[var(--color-muted-foreground)]">
            Drop a PDF and the backend returns a hardcoded analysis matching
            the real response schema. Replaced by Gemini extraction in step 3.
          </p>
          <FileUpload onAnalyzed={(r) => setReport(r)} />
        </section>

        {report ? (
          <section className="space-y-6">
            <div className="rounded-xl border border-[var(--color-border)] bg-[var(--color-card)] p-5">
              <div className="flex items-center justify-between gap-3">
                <div>
                  <h2 className="text-lg font-semibold">
                    {report.document.filename}
                  </h2>
                  <p className="text-xs text-[var(--color-muted-foreground)]">
                    {report.document.page_count} pages · {report.document.word_count} words ·
                    sha256 {report.document.sha256.slice(0, 12)}…
                  </p>
                </div>
                <SeverityBadge severity={report.overall_severity} />
              </div>
              <p className="mt-4 text-sm leading-relaxed">{report.summary}</p>
            </div>

            <div className="space-y-4">
              <h3 className="text-base font-semibold">
                Flagged clauses ({report.clauses.length})
              </h3>
              {report.clauses.map((c) => (
                <article
                  key={c.id}
                  className="rounded-xl border border-[var(--color-border)] bg-[var(--color-card)] p-5"
                >
                  <div className="mb-2 flex items-center justify-between gap-3">
                    <div>
                      <p className="text-xs uppercase tracking-wide text-[var(--color-muted-foreground)]">
                        {c.type.replaceAll("_", " ")}
                      </p>
                      <h4 className="text-base font-semibold">
                        {c.heading ?? "Untitled clause"}
                      </h4>
                    </div>
                    {c.risks[0] ? (
                      <SeverityBadge severity={c.risks[0].severity} />
                    ) : null}
                  </div>
                  <blockquote className="mb-4 border-l-2 border-[var(--color-border)] pl-3 text-sm italic text-[var(--color-muted-foreground)]">
                    {c.text}
                  </blockquote>
                  <p className="mb-3 text-xs text-[var(--color-muted-foreground)]">
                    Page {c.citation.page} · cited:{" "}
                    <span className="italic">“{c.citation.quote}”</span>
                  </p>
                  {c.risks.length === 0 ? (
                    <p className="rounded-md border border-dashed border-[var(--color-border)] px-3 py-2 text-xs text-[var(--color-muted-foreground)]">
                      Risk analysis pending — lawyer / adversary / consequence
                      agents run in step 5.
                    </p>
                  ) : (
                    c.risks.map((r) => (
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
              ))}
            </div>
          </section>
        ) : null}

        <footer className="pt-8 text-center text-xs text-[var(--color-muted-foreground)]">
          LexGuard is an analysis tool, not a substitute for legal advice.
        </footer>
      </main>
    </div>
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
