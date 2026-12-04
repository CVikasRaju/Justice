import { AnalysisWorkbench } from "@/components/analysis-workbench";
import { CrosswalkMapper } from "@/components/crosswalk-mapper";
import { DocumentUpload } from "@/components/document-upload";
import { parseCrosswalk, profileRowSchema } from "@/lib/api/rows";
import type { CaseFacts } from "@/lib/api/types";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function AdvocatePage() {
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

  const { data: crosswalk } = await supabase
    .from("statutory_crosswalk")
    .select(
      "old_act_code, old_section, new_act_code, new_section, change_summary, punishment_delta, procedural_delta",
    )
    .order("old_act_code")
    .order("old_section");

  const parsedProfile = profileRowSchema.safeParse(profile);
  const facts: CaseFacts = {};
  if (parsedProfile.success && parsedProfile.data.state_jurisdiction) {
    facts.jurisdiction_state = parsedProfile.data.state_jurisdiction;
  }

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Advocate workspace
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Map repealed codes to the active criminal laws, build strategy with
          verified authorities and draft a court-ready pleading.
        </p>
      </header>

      <CrosswalkMapper rows={parseCrosswalk(crosswalk)} />

      <AnalysisWorkbench
        title="Case strategy and counter-arguments"
        description="Legal ingredients, supporting and opposing authorities, and procedural lapses."
        initialQuery="Build the strongest case strategy with supporting and opposing arguments."
        facts={facts}
        roleMode="advocate"
        submitLabel="Build strategy"
      />

      <DocumentUpload
        title="Procedural lapse scanner"
        description="Upload an FIR, arrest memo or charge sheet and check it against mandatory BNSS and BSA procedure."
        query="Identify every procedural lapse in this document against the BNSS and BSA."
        facts={facts}
      />

      <AnalysisWorkbench
        title="Court-ready pleading drafter"
        description="Draft a structured Indian pleading grounded in verified citations."
        initialQuery="Draft a court-ready pleading for this case."
        facts={facts}
        roleMode="advocate"
        submitLabel="Generate pleading draft"
        draftRequested
      />
    </div>
  );
}
