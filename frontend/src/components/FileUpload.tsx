import { useCallback, useRef, useState } from "react";
import { FileText, Loader2, Upload } from "lucide-react";

import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import type { AnalyzeResponse } from "@/types/api";

interface FileUploadProps {
  onAnalyzed: (response: AnalyzeResponse, file: File) => void;
}

export function FileUpload({ onAnalyzed }: FileUploadProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [dragOver, setDragOver] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedName, setSelectedName] = useState<string | null>(null);

  const submit = useCallback(
    async (file: File) => {
      setLoading(true);
      setError(null);
      setSelectedName(file.name);
      try {
        const form = new FormData();
        form.append("file", file);
        // In dev, leave the path relative so Vite's proxy forwards to :8000.
        // In prod (Vercel), set VITE_BACKEND_URL to the Cloud Run URL.
        const backend = import.meta.env.VITE_BACKEND_URL ?? "";
        const res = await fetch(`${backend}/analyze`, { method: "POST", body: form });
        if (!res.ok) {
          const body = await res.text();
          throw new Error(`Backend ${res.status}: ${body.slice(0, 200)}`);
        }
        const data = (await res.json()) as AnalyzeResponse;
        onAnalyzed(data, file);
      } catch (e) {
        setError(e instanceof Error ? e.message : "Upload failed.");
      } finally {
        setLoading(false);
      }
    },
    [onAnalyzed],
  );

  const onPick = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) void submit(file);
  };

  const onDrop = (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDragOver(false);
    const file = e.dataTransfer.files?.[0];
    if (file) void submit(file);
  };

  return (
    <div className="flex flex-col gap-3">
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setDragOver(true);
        }}
        onDragLeave={() => setDragOver(false)}
        onDrop={onDrop}
        className={cn(
          "flex flex-col items-center justify-center gap-3 rounded-xl border-2 border-dashed p-10 text-center transition-colors",
          dragOver
            ? "border-[var(--color-primary)] bg-[var(--color-accent)]"
            : "border-[var(--color-border)] bg-[var(--color-card)]",
        )}
      >
        {loading ? (
          <Loader2 className="h-8 w-8 animate-spin text-[var(--color-muted-foreground)]" />
        ) : selectedName ? (
          <FileText className="h-8 w-8 text-[var(--color-muted-foreground)]" />
        ) : (
          <Upload className="h-8 w-8 text-[var(--color-muted-foreground)]" />
        )}
        <div className="space-y-1">
          <p className="text-sm font-medium">
            {loading
              ? "Analyzing…"
              : selectedName
                ? selectedName
                : "Drop a contract PDF here"}
          </p>
          <p className="text-xs text-[var(--color-muted-foreground)]">
            {loading
              ? "Backend is processing your document."
              : "PDF, DOCX, or scanned — under 15 MB."}
          </p>
        </div>
        <input
          ref={inputRef}
          type="file"
          accept=".pdf,.docx,application/pdf"
          className="hidden"
          onChange={onPick}
          disabled={loading}
        />
        <Button
          variant="outline"
          onClick={() => inputRef.current?.click()}
          disabled={loading}
          type="button"
        >
          {selectedName ? "Choose a different file" : "Choose a file"}
        </Button>
      </div>
      {error ? (
        <p className="rounded-md border border-[var(--color-destructive)] bg-[var(--color-destructive)]/10 px-3 py-2 text-sm text-[var(--color-destructive)]">
          {error}
        </p>
      ) : null}
    </div>
  );
}
