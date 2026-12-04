import { AnalysisWorkbench } from "@/components/analysis-workbench";
import { ComplianceChecklist } from "@/components/compliance-checklist";
import { DocumentUpload } from "@/components/document-upload";
import { parseStatuteChunks, profileRowSchema } from "@/lib/api/rows";
import type { CaseFacts } from "@/lib/api/types";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

const BNSS_SECTIONS = ["35", "105", "173", "176"];

export default async function PolicePage() {
  const supabase = await createSupabaseServerClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    return null;
  }

  const { data: profile } = await supabase
    .from("profiles")
    .select("role, full_name, is_adult_confirmed, state_jurisdiction")
    .eq("id", user.id)
    .maybeSingle();

  const { data: chunks } = await supabase
    .from("statute_chunks")
    .select("section_number, heading, content")
    .eq("act_code", "BNSS_2023")
    .in("section_number", BNSS_SECTIONS)
    .order("section_number");

  const parsedProfile = profileRowSchema.safeParse(profile);
  const facts: CaseFacts = {};
  if (parsedProfile.success && parsedProfile.data.state_jurisdiction) {
    facts.jurisdiction_state = parsedProfile.data.state_jurisdiction;
    facts.fir_registered = true;
    facts.arrest_status = false;
  }

  const items = parseStatuteChunks(chunks).sort(
    (left, right) =>
      Number(left.section_number) - Number(right.section_number),
  );

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Investigating officer workspace
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Translate an incident into BNS sections and work through mandatory BNSS
          and BSA compliance before filing a charge sheet.
        </p>
      </header>

      <AnalysisWorkbench
        title="Incident to BNS section recommender"
        description="Recommend the BNS sections with rationale, cognizability, bailability and triable court."
        initialQuery="Recommend the BNS sections for this incident and explain cognizability, bailability and the triable court."
        facts={facts}
        roleMode="police_io"
        submitLabel="Recommend sections"
      />

      <ComplianceChecklist items={items} />

      <DocumentUpload
        title="Charge-sheet readiness audit"
        description="Audit a draft charge sheet against BNSS timelines and BSA electronic-evidence requirements."
        query="Audit this charge sheet for BNSS timeline and BSA electronic-evidence gaps."
        facts={facts}
      />

      <AnalysisWorkbench
        title="Compliance gap review"
        description="Ask about a specific BNSS or BSA obligation in this investigation."
        initialQuery="Which mandatory BNSS compliance step should I complete next in this investigation?"
        facts={facts}
        roleMode="police_io"
        submitLabel="Review compliance"
      />
    </div>
  );
}
