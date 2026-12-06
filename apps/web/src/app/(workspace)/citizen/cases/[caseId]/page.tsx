import { notFound } from "next/navigation";

import { CaseWorkspace } from "@/components/case-workspace";
import { caseRowSchema, toAnalysisResponse } from "@/lib/api/rows";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function CasePage({
  params,
}: {
  params: Promise<{ caseId: string }>;
}) {
  const { caseId } = await params;
  const supabase = await createSupabaseServerClient();

  const { data: caseRow } = await supabase
    .from("cases")
    .select(
      "id, title, domain, status, jurisdiction_state, created_at, role_mode, is_case_pack_unlocked, intake_facts",
    )
    .eq("id", caseId)
    .maybeSingle();

  const parsedCase = caseRowSchema.safeParse(caseRow);
  if (!parsedCase.success) {
    notFound();
  }

  const { data: analysisRow } = await supabase
    .from("case_analyses")
    .select(
      "structured_output, verified_citations, citation_verification_passed, model_used",
    )
    .eq("case_id", caseId)
    .order("created_at", { ascending: false })
    .limit(1)
    .maybeSingle();

  let latest = null;
  if (analysisRow) {
    try {
      latest = toAnalysisResponse(analysisRow);
    } catch {
      latest = null;
    }
  }

  return (
    <CaseWorkspace
      caseId={parsedCase.data.id}
      title={parsedCase.data.title}
      domain={parsedCase.data.domain}
      jurisdictionState={parsedCase.data.jurisdiction_state}
      isCasePackUnlocked={parsedCase.data.is_case_pack_unlocked}
      facts={parsedCase.data.intake_facts}
      latest={latest}
    />
  );
}
