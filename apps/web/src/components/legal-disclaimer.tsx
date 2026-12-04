import { LEGAL_DISCLAIMER } from "@/lib/legal/disclaimer";

export function LegalDisclaimer({ compact = false }: { compact?: boolean }) {
  return (
    <aside
      role="note"
      aria-label="Legal information disclaimer"
      className={
        compact
          ? "rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs leading-relaxed text-amber-950"
          : "rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm leading-relaxed text-amber-950"
      }
    >
      <span className="font-semibold">Legal information, not legal advice. </span>
      {LEGAL_DISCLAIMER}
    </aside>
  );
}
