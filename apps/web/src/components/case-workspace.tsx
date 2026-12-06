import Link from "next/link";

import { AnalysisResult } from "@/components/analysis-result";
import { AnalysisWorkbench } from "@/components/analysis-workbench";
import { DocumentUpload } from "@/components/document-upload";
import type { AnalysisResponse, CaseFacts } from "@/lib/api/types";

interface CaseWorkspaceProps {
  caseId: string;
  title: string;
  domain: string;
  jurisdictionState: string | null;
  isCasePackUnlocked?: boolean;
  facts: CaseFacts;
  latest: AnalysisResponse | null;
}

export function CaseWorkspace({
  caseId,
  title,
  domain,
  jurisdictionState,
  isCasePackUnlocked = false,
  facts,
  latest,
}: CaseWorkspaceProps) {
  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4 rounded-2xl border border-slate-200 bg-white p-5">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-amber-700">
            {domain} · {jurisdictionState ?? "State not set"}
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-slate-900">
            {title}
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Every answer below is grounded in stored statutory text and verified
            before display.
          </p>
        </div>

        <div className="flex flex-col items-start gap-2 sm:items-end">
          <span
            className={
              isCasePackUnlocked
                ? "rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800"
                : "rounded-full bg-amber-50 px-3 py-1 text-xs font-semibold text-amber-900"
            }
          >
            {isCasePackUnlocked
              ? "Case Pack unlocked"
              : "Free case (basic Q&A)"}
          </span>
          {!isCasePackUnlocked ? (
            <Link
              href={`/pricing?case_id=${encodeURIComponent(caseId)}`}
              className="text-xs font-semibold text-slate-900 underline hover:text-slate-700"
            >
              Unlock Case Pack for OCR &amp; complaint drafting
            </Link>
          ) : null}
        </div>
      </header>

      <AnalysisWorkbench
        title="Ask about this case"
        description="Plain-language rights, charge meaning, opponent violations and immediate next steps."
        initialQuery="Explain my rights, every charge or violation involved, and what I should do next."
        facts={facts}
        caseId={caseId}
        domain={domain}
        roleMode="citizen"
        submitLabel="Analyse with verified law"
      />

      <DocumentUpload
        title="Decode an FIR or legal notice"
        description="Upload an FIR, summons or legal notice to strip PII and get a plain-language charge breakdown."
        query="Explain every charge in this document in plain language and list the immediate steps."
        caseId={caseId}
        facts={facts}
      />

      <AnalysisWorkbench
        title="Complaint and grievance builder"
        description="Generate a structured complaint, cybercrime summary or formal grievance letter grounded in verified citations."
        initialQuery="Draft a structured complaint or formal grievance letter for this incident."
        facts={facts}
        caseId={caseId}
        domain={domain}
        roleMode="citizen"
        submitLabel="Generate complaint draft"
        draftRequested
      />

      {latest ? (
        <section className="space-y-3">
          <h2 className="text-lg font-semibold text-slate-900">
            Most recent saved analysis
          </h2>
          <AnalysisResult response={latest} caseId={caseId} />
        </section>
      ) : null}
    </div>
  );
}
