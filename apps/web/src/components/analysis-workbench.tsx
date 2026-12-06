"use client";

import { useId, useState, type FormEvent } from "react";

import { AnalysisResult } from "@/components/analysis-result";
import { analyzeCase, generateDraft } from "@/lib/api/client";
import type {
  AnalysisResponse,
  CaseFacts,
  RoleMode,
} from "@/lib/api/types";

interface AnalysisWorkbenchProps {
  title: string;
  description: string;
  initialQuery: string;
  facts: CaseFacts;
  caseId?: string | null;
  domain?: string | null;
  roleMode: RoleMode;
  submitLabel: string;
  draftRequested?: boolean;
  endpoint?: string;
}

export function AnalysisWorkbench({
  title,
  description,
  initialQuery,
  facts,
  caseId,
  domain,
  roleMode,
  submitLabel,
  draftRequested = false,
  endpoint,
}: AnalysisWorkbenchProps) {
  const queryId = useId();
  const [query, setQuery] = useState(initialQuery);
  const [questions, setQuestions] = useState<string[] | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function run(clarificationAnswers: Record<string, string>) {
    setBusy(true);
    setError(null);
    try {
      const response = draftRequested
        ? await generateDraft({
            query,
            facts,
            caseId,
            clarificationAnswers,
          })
        : await analyzeCase({
            query,
            facts,
            domain,
            caseId,
            clarificationAnswers,
            endpoint,
          });

      if (response.state === "CLARIFY") {
        setQuestions(response.clarification_questions);
        setResult(null);
      } else {
        setQuestions(null);
        setResult(response);
      }
    } catch (analysisError) {
      setError(
        analysisError instanceof Error
          ? analysisError.message
          : "The analysis could not be completed",
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setAnswers({});
    await run({});
  }

  async function handleClarify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await run(answers);
  }

  return (
    <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-amber-700">
          {roleMode === "advocate"
            ? "Advocate"
            : roleMode === "police_io"
              ? "Police"
              : "Citizen"}
        </p>
        <h2 className="mt-1 text-lg font-semibold text-slate-900">{title}</h2>
        <p className="mt-1 text-sm text-slate-600">{description}</p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-3">
        <label
          htmlFor={queryId}
          className="block text-sm font-medium text-slate-800"
        >
          Case query
        </label>
        <textarea
          id={queryId}
          required
          minLength={3}
          maxLength={5000}
          rows={4}
          value={query}
          onChange={(event) => setQuery(event.target.value)}
          className="w-full rounded-lg border border-slate-300 p-3 text-sm focus:border-slate-500 focus:outline-none"
        />
        <button
          type="submit"
          disabled={busy || query.trim().length < 3}
          className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
        >
          {busy ? "Working…" : submitLabel}
        </button>
      </form>

      {error ? (
        <div role="alert" className="space-y-2 rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800">
          <p>{error}</p>
          {error.toLowerCase().includes("payment") ||
          error.toLowerCase().includes("upgrade") ? (
            <p className="text-xs">
              OCR and drafting need a paid plan or an unlocked Case Pack. Nothing
              is unlocked from the browser.
            </p>
          ) : null}
        </div>
      ) : null}

      {questions ? (
        <form
          onSubmit={handleClarify}
          className="space-y-3 rounded-xl border border-slate-200 bg-slate-50 p-4"
        >
          <p className="text-sm font-semibold text-slate-900">
            The facts above are not enough to answer safely.
          </p>
          <p className="text-xs text-slate-600">
            Answer these questions instead of letting the model assume them.
          </p>
          {questions.map((question) => {
            const id = `clarify-${question}`;
            return (
              <div key={question}>
                <label
                  htmlFor={id}
                  className="block text-sm text-slate-800"
                >
                  {question}
                </label>
                <input
                  id={id}
                  required
                  value={answers[question] ?? ""}
                  onChange={(event) =>
                    setAnswers((current) => ({
                      ...current,
                      [question]: event.target.value,
                    }))
                  }
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
                />
              </div>
            );
          })}
          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          >
            {busy ? "Working…" : "Answer and continue"}
          </button>
        </form>
      ) : null}

      {result ? <AnalysisResult response={result} caseId={caseId} /> : null}
    </section>
  );
}
