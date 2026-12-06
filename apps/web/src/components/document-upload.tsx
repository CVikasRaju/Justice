"use client";

import { useId, useState, type ChangeEvent, type FormEvent } from "react";

import { AnalysisResult } from "@/components/analysis-result";
import { analyzeDocument, validateUpload } from "@/lib/api/client";
import type { AnalysisResponse, CaseFacts } from "@/lib/api/types";

interface DocumentUploadProps {
  title: string;
  description: string;
  query: string;
  caseId?: string | null;
  facts: CaseFacts;
}

export function DocumentUpload({
  title,
  description,
  query,
  caseId,
  facts,
}: DocumentUploadProps) {
  const fileInputId = useId();
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const selected = event.target.files?.[0] ?? null;
    setResult(null);
    setError(null);
    if (!selected) {
      setFile(null);
      return;
    }
    const problem = validateUpload(selected);
    if (problem) {
      setFile(null);
      setError(problem);
      return;
    }
    setFile(selected);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!file) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      const response = await analyzeDocument(file, {
        caseId,
        query,
        facts,
      });
      if (response.state === "CLARIFY") {
        setError(response.clarification_questions.join(" "));
      } else {
        setResult(response);
      }
    } catch (uploadError) {
      setError(
        uploadError instanceof Error
          ? uploadError.message
          : "The document could not be analysed",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
        <p className="mt-1 text-sm text-slate-600">{description}</p>
        <p className="mt-2 text-xs text-slate-500">
          PDF, JPEG or PNG up to 10 MB and 30 pages. Identifiers are stripped
          before any model call; only the redacted text is stored.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-3">
        <label
          htmlFor={fileInputId}
          className="block text-sm font-medium text-slate-800"
        >
          Case document
        </label>
        <input
          id={fileInputId}
          type="file"
          accept="application/pdf,image/jpeg,image/png"
          onChange={handleFile}
          className="block w-full rounded-lg border border-slate-300 bg-white p-2 text-sm"
        />
        <button
          type="submit"
          disabled={!file || busy}
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
        >
          {busy ? "Extracting and analysing…" : "Analyse document"}
        </button>
      </form>

      {error ? (
        <p
          role="alert"
          className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800"
        >
          {error}
        </p>
      ) : null}

      {result ? <AnalysisResult response={result} caseId={caseId} /> : null}
    </section>
  );
}
