import type { VerifiedCitation } from "@/lib/api/types";

interface CitationDrawerProps {
  citations: VerifiedCitation[];
  unverifiedRemoved?: number;
}

export function CitationDrawer({
  citations,
  unverifiedRemoved = 0,
}: CitationDrawerProps) {
  return (
    <section
      aria-labelledby="citations-heading"
      className="rounded-2xl border border-slate-200 bg-white p-5"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2
          id="citations-heading"
          className="text-base font-semibold text-slate-900"
        >
          Verified citations
        </h2>
        <p className="text-xs text-slate-500">
          Checked against the bare-Act corpus, not model memory
        </p>
      </div>

      {citations.length === 0 ? (
        <p className="mt-3 text-sm text-slate-600">
          No citation could be verified for this answer.
        </p>
      ) : (
        <ul className="mt-4 space-y-3">
          {citations.map((citation) => (
            <li
              key={`${citation.act_code}-${citation.section_number}`}
              className="rounded-xl border border-slate-200"
            >
              <details className="group">
                <summary className="flex cursor-pointer flex-wrap items-center gap-2 px-4 py-3 text-sm">
                  <span className="font-semibold text-slate-900">
                    {citation.act_code} · Section {citation.section_number}
                  </span>
                  <span className="text-slate-600">{citation.heading}</span>
                  <span className="ml-auto rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-800">
                    {citation.status === "ACTIVE" ? "In force" : citation.status}
                  </span>
                </summary>
                <div className="border-t border-slate-100 px-4 py-3 text-sm leading-relaxed text-slate-700">
                  {citation.quote_snippet ? (
                    <p className="mb-2 text-slate-600">
                      Cited passage: “{citation.quote_snippet}”
                    </p>
                  ) : null}
                  <p className="whitespace-pre-line">{citation.canonical_text}</p>
                </div>
              </details>
            </li>
          ))}
        </ul>
      )}

      {unverifiedRemoved > 0 ? (
        <p className="mt-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
          {unverifiedRemoved} unverified reference
          {unverifiedRemoved === 1 ? "" : "s"} removed before display. Only
          provisions found in the bare-Act corpus are shown above.
        </p>
      ) : null}
    </section>
  );
}
