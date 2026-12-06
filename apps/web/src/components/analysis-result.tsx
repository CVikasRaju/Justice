import { CitationDrawer } from "@/components/citation-drawer";
import { ComplaintExport } from "@/components/complaint-export";
import { LegalDisclaimer } from "@/components/legal-disclaimer";
import type { AnalysisResponse } from "@/lib/api/types";

interface AnalysisResultProps {
  response: AnalysisResponse;
  caseId?: string | null;
}

function List({ title, items }: { title: string; items: string[] }) {
  if (items.length === 0) {
    return null;
  }
  return (
    <section>
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      <ul className="mt-2 space-y-1.5 text-sm text-slate-700">
        {items.map((item) => (
          <li key={item} className="flex gap-2">
            <span aria-hidden="true" className="mt-0.5 text-amber-600">
              •
            </span>
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </section>
  );
}

export function AnalysisResult({ response, caseId }: AnalysisResultProps) {
  const output = response.output;

  return (
    <div className="space-y-5">
      <LegalDisclaimer compact />

      {response.requires_regeneration ? (
        <p
          role="alert"
          className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-900"
        >
          This answer still contained references that failed verification. It is
          shown for context only; regenerate before relying on it.
        </p>
      ) : null}

      {output ? (
        <article className="space-y-5 rounded-2xl border border-slate-200 bg-white p-5">
          {output.role_mode === "citizen" ? (
            <>
              <section>
                <h2 className="text-base font-semibold text-slate-900">
                  In plain language
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-slate-700">
                  {output.plain_language_summary}
                </p>
              </section>
              <List title="Your rights" items={output.rights} />
              {output.charge_breakdown.length > 0 ? (
                <section>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Charge breakdown
                  </h3>
                  <div className="mt-2 overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="text-xs uppercase tracking-wide text-slate-500">
                        <tr>
                          <th className="py-2 pr-4">Offence</th>
                          <th className="py-2 pr-4">Section</th>
                          <th className="py-2 pr-4">Nature</th>
                          <th className="py-2">Punishment</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 text-slate-700">
                        {output.charge_breakdown.map((charge) => (
                          <tr key={`${charge.section}-${charge.offence}`}>
                            <td className="py-2 pr-4">{charge.offence}</td>
                            <td className="py-2 pr-4">{charge.section}</td>
                            <td className="py-2 pr-4">{charge.nature}</td>
                            <td className="py-2">{charge.punishment}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>
              ) : null}
              <List title="Do this next" items={output.immediate_steps} />
            </>
          ) : null}

          {output.role_mode === "advocate" ? (
            <>
              <section>
                <h2 className="text-base font-semibold text-slate-900">
                  Issue summary
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-slate-700">
                  {output.issue_summary}
                </p>
              </section>
              <List title="Applicable law" items={output.applicable_law} />
              <List
                title="Legal ingredients"
                items={output.legal_ingredients}
              />
              <List
                title="Supporting arguments"
                items={output.supporting_arguments}
              />
              <List
                title="Opposing arguments"
                items={output.opposing_arguments}
              />
              <List
                title="Procedural lapses"
                items={output.procedural_lapses}
              />
            </>
          ) : null}

          {output.role_mode === "police_io" ? (
            <>
              <section>
                <h2 className="text-base font-semibold text-slate-900">
                  Incident summary
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-slate-700">
                  {output.incident_summary}
                </p>
              </section>
              <List
                title="Recommended sections"
                items={output.recommended_sections}
              />
              {output.compliance_checklist.length > 0 ? (
                <section>
                  <h3 className="text-sm font-semibold text-slate-900">
                    Compliance checklist
                  </h3>
                  <ul className="mt-2 space-y-2 text-sm text-slate-700">
                    {output.compliance_checklist.map((item) => (
                      <li
                        key={`${item.authority}-${item.requirement}`}
                        className="rounded-lg border border-slate-200 p-3"
                      >
                        <p className="font-semibold text-slate-900">
                          {item.requirement}
                        </p>
                        <p className="mt-1 text-xs text-slate-500">
                          {item.authority} · {item.status}
                        </p>
                        <p className="mt-1">{item.note}</p>
                      </li>
                    ))}
                  </ul>
                </section>
              ) : null}
              <List
                title="Charge-sheet gaps"
                items={output.charge_sheet_gaps}
              />
            </>
          ) : null}

          {output.draft ? (
            <section>
              <h3 className="text-sm font-semibold text-slate-900">
                Draft (verify before filing)
              </h3>
              <pre className="mt-2 overflow-x-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-xs leading-relaxed text-slate-800">
                {output.draft}
              </pre>
            </section>
          ) : null}
        </article>
      ) : null}

      <CitationDrawer
        citations={response.verified_citations}
        unverifiedRemoved={response.unverified_citations_removed}
      />

      {caseId || output?.draft ? (
        <ComplaintExport caseId={caseId} draftText={output?.draft ?? null} />
      ) : null}
    </div>
  );
}
