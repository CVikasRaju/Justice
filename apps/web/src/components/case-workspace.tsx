import { AnalysisResult } from "@/components/analysis-result";
import { AnalysisWorkbench } from "@/components/analysis-workbench";
import { DocumentUpload } from "@/components/document-upload";
import type { AnalysisResponse, CaseFacts } from "@/lib/api/types";

interface CaseWorkspaceProps {
  caseId: string;
  title: string;
  domain: string;
  jurisdictionState: string | null;
  facts: CaseFacts;
  latest: AnalysisResponse | null;
}

export function CaseWorkspace({
  caseId,
  title,
  domain,
  jurisdictionState,
  facts,
  latest,
}: CaseWorkspaceProps) {
  return (
    <div className="space-y-6">
      <header className="rounded-2xl border border-slate-200 bg-white p-5">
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
      </header>

      <AnalysisWorkbench
        title="Ask about this case"
        description="Plain-language rights, charge meaning, immediate steps and a complaint draft."
        initialQuery="Explain my rights, every charge I face and what I should do next."
        facts={facts}
        caseId={caseId}
        domain={domain}
        roleMode="citizen"
        submitLabel="Analyse with verified law"
      />

      <DocumentUpload
        title="Decode a document"
        description="Upload an FIR, summons or legal notice to get a plain-language charge breakdown."
        query="Explain every charge in this document in plain language and list the immediate steps."
        caseId={caseId}
        facts={facts}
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
