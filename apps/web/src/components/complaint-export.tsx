"use client";

import { useState } from "react";

interface ComplaintExportProps {
  caseId?: string | null;
  draftText?: string | null;
}

export function ComplaintExport({ caseId, draftText }: ComplaintExportProps) {
  const [copied, setCopied] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function copyDraft() {
    if (!draftText) {
      return;
    }
    try {
      await navigator.clipboard.writeText(draftText);
      setCopied(true);
      setError(null);
    } catch {
      setError("The draft could not be copied in this browser.");
    }
  }

  async function download(format: "pdf" | "docx") {
    if (!caseId) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const response = await fetch("/api/export", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ caseId, format }),
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as {
          detail?: string;
        };
        throw new Error(body.detail ?? "The export could not be generated");
      }
      const blob = await response.blob();
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = `draft-${caseId.slice(0, 8)}.${format}`;
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
    } catch (downloadError) {
      setError(
        downloadError instanceof Error
          ? downloadError.message
          : "The export could not be generated",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-4">
      <p className="text-sm font-semibold text-slate-900">Export this draft</p>
      <p className="mt-1 text-xs text-slate-500">
        {caseId
          ? "Files are generated server-side from the stored, verified analysis."
          : "Copy the verified draft text below. Save or open a case to export PDF and DOCX files."}
      </p>
      <div className="mt-3 flex flex-wrap gap-2">
        <button
          type="button"
          onClick={copyDraft}
          disabled={!draftText}
          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 disabled:opacity-50"
        >
          {copied ? "Copied" : "Copy draft"}
        </button>
        {caseId ? (
          <>
            <button
              type="button"
              onClick={() => void download("docx")}
              disabled={busy}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 disabled:opacity-50"
            >
              Download DOCX
            </button>
            <button
              type="button"
              onClick={() => void download("pdf")}
              disabled={busy}
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 disabled:opacity-50"
            >
              Download PDF
            </button>
          </>
        ) : null}
      </div>
      {error ? (
        <p role="alert" className="mt-2 text-xs text-red-700">
          {error}
        </p>
      ) : null}
    </div>
  );
}
