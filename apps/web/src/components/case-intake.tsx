"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { AnalysisResult } from "@/components/analysis-result";
import { analyzeCase, postJson } from "@/lib/api/client";
import type {
  AnalysisResponse,
  CaseDomain,
  CaseSummary,
  CaseFacts,
} from "@/lib/api/types";

const DOMAINS: { value: CaseDomain; label: string }[] = [
  { value: "CRIMINAL", label: "Criminal" },
  { value: "CONSTITUTIONAL", label: "Constitutional" },
  { value: "CYBER", label: "Cyber" },
  { value: "CONSUMER", label: "Consumer" },
  { value: "PROPERTY", label: "Property and tenancy" },
];

const STATES = [
  "Karnataka",
  "Maharashtra",
  "Delhi",
  "Tamil Nadu",
  "Telangana",
  "Kerala",
  "Gujarat",
  "West Bengal",
  "Uttar Pradesh",
  "Rajasthan",
  "Madhya Pradesh",
  "Punjab",
  "Haryana",
  "Odisha",
  "Bihar",
  "Assam",
];

interface CaseIntakeProps {
  cases: CaseSummary[];
  defaultState: string;
}

export function CaseIntake({ cases, defaultState }: CaseIntakeProps) {
  const router = useRouter();
  const [title, setTitle] = useState("");
  const [domain, setDomain] = useState<CaseDomain>("CRIMINAL");
  const [state, setState] = useState(
    STATES.includes(defaultState) ? defaultState : "Karnataka",
  );
  const [description, setDescription] = useState("");
  const [firRegistered, setFirRegistered] = useState("unknown");
  const [arrested, setArrested] = useState("unknown");
  const [questions, setQuestions] = useState<string[] | null>(null);
  const [answers, setAnswers] = useState<Record<string, string>>({});
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [caseId, setCaseId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  function facts(): CaseFacts {
    const payload: CaseFacts = { jurisdiction_state: state };
    if (firRegistered !== "unknown") {
      payload.fir_registered = firRegistered === "yes";
    }
    if (arrested !== "unknown") {
      payload.arrest_status = arrested === "yes";
    }
    return payload;
  }

  async function startAnalysis(
    targetCaseId: string,
    descriptionText: string,
    clarificationAnswers: Record<string, string>,
  ) {
    const response = await analyzeCase({
      query: descriptionText,
      facts: facts(),
      domain,
      caseId: targetCaseId,
      clarificationAnswers,
    });
    if (response.state === "CLARIFY") {
      setQuestions(response.clarification_questions);
      setResult(null);
    } else {
      setQuestions(null);
      setResult(response);
    }
    router.refresh();
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const created = await postJson<CaseSummary>("/api/v1/cases", {
        title,
        domain,
        jurisdiction_state: state,
        intake_facts: facts(),
      });
      setCaseId(created.id);
      await startAnalysis(created.id, description, {});
    } catch (intakeError) {
      setError(
        intakeError instanceof Error
          ? intakeError.message
          : "The case could not be created",
      );
    } finally {
      setBusy(false);
    }
  }

  async function handleClarify(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!caseId) {
      return;
    }
    setBusy(true);
    setError(null);
    try {
      await startAnalysis(caseId, description, answers);
    } catch (clarifyError) {
      setError(
        clarifyError instanceof Error
          ? clarifyError.message
          : "The clarification could not be saved",
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-semibold text-slate-900">
          Start with your incident
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          A short, guided intake. The engine asks only for the facts that change
          the legal answer, and never invents them.
        </p>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4">
          <div>
            <label
              htmlFor="case-title"
              className="block text-sm font-medium text-slate-800"
            >
              Short case title
            </label>
            <input
              id="case-title"
              required
              minLength={3}
              maxLength={200}
              value={title}
              onChange={(event) => setTitle(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="case-domain"
                className="block text-sm font-medium text-slate-800"
              >
                Area of law
              </label>
              <select
                id="case-domain"
                value={domain}
                onChange={(event) =>
                  setDomain(event.target.value as CaseDomain)
                }
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {DOMAINS.map((option) => (
                  <option key={option.value} value={option.value}>
                    {option.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label
                htmlFor="case-state"
                className="block text-sm font-medium text-slate-800"
              >
                State or Union Territory
              </label>
              <select
                id="case-state"
                value={state}
                onChange={(event) => setState(event.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                {STATES.map((option) => (
                  <option key={option} value={option}>
                    {option}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label
              htmlFor="case-description"
              className="block text-sm font-medium text-slate-800"
            >
              What happened?
            </label>
            <textarea
              id="case-description"
              required
              minLength={3}
              maxLength={5000}
              rows={5}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 p-3 text-sm"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label
                htmlFor="fir-status"
                className="block text-sm font-medium text-slate-800"
              >
                Has an FIR been registered?
              </label>
              <select
                id="fir-status"
                value={firRegistered}
                onChange={(event) => setFirRegistered(event.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="unknown">Not sure yet</option>
                <option value="yes">Yes, an FIR is registered</option>
                <option value="no">No FIR registered</option>
              </select>
            </div>

            <div>
              <label
                htmlFor="arrest-status"
                className="block text-sm font-medium text-slate-800"
              >
                Has anyone been arrested or detained?
              </label>
              <select
                id="arrest-status"
                value={arrested}
                onChange={(event) => setArrested(event.target.value)}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
              >
                <option value="unknown">Not sure yet</option>
                <option value="yes">Yes, someone is in custody</option>
                <option value="no">No arrest so far</option>
              </select>
            </div>
          </div>

          {error ? (
            <p
              role="alert"
              className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800"
            >
              {error}
            </p>
          ) : null}

          <button
            type="submit"
            disabled={busy}
            className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
          >
            {busy ? "Working…" : "Create case and analyse"}
          </button>
        </form>
      </section>

      {questions ? (
        <form
          onSubmit={handleClarify}
          className="space-y-3 rounded-2xl border border-amber-300 bg-amber-50 p-5"
        >
          <h2 className="text-base font-semibold text-amber-950">
            A few facts are still missing
          </h2>
          <p className="text-sm text-amber-900">
            Answer these instead of letting the model guess. You can correct any
            answer later.
          </p>
          {questions.map((question) => {
            const id = `intake-clarify-${question}`;
            return (
              <div key={question}>
                <label htmlFor={id} className="block text-sm text-amber-950">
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
                  className="mt-1 w-full rounded-lg border border-amber-300 bg-white px-3 py-2 text-sm"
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

      {result && caseId ? (
        <AnalysisResult response={result} caseId={caseId} />
      ) : null}

      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-semibold text-slate-900">Your cases</h2>
        {cases.length === 0 ? (
          <p className="mt-2 text-sm text-slate-600">
            No cases yet. Start one above.
          </p>
        ) : (
          <ul className="mt-3 space-y-2">
            {cases.map((item) => (
              <li
                key={item.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-200 p-3"
              >
                <div>
                  <p className="text-sm font-semibold text-slate-900">
                    {item.title}
                  </p>
                  <p className="text-xs text-slate-500">
                    {item.domain} · {item.jurisdiction_state ?? "State not set"} ·{" "}
                    {item.status}
                    {item.is_case_pack_unlocked ? " · Case Pack unlocked" : ""}
                  </p>
                </div>
                <a
                  href={`/citizen/cases/${item.id}`}
                  className="text-xs font-semibold text-slate-900 underline"
                >
                  Open case
                </a>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
