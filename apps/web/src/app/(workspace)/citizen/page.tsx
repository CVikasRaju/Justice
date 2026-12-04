import { CaseIntake } from "@/components/case-intake";
import { parseCases, profileRowSchema } from "@/lib/api/rows";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function CitizenPage() {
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

  const { data: cases } = await supabase
    .from("cases")
    .select(
      "id, title, domain, status, jurisdiction_state, created_at, role_mode, is_case_pack_unlocked",
    )
    .eq("user_id", user.id)
    .order("created_at", { ascending: false });

  const parsedProfile = profileRowSchema.safeParse(profile);

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Citizen workspace
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Understand a legal incident in plain language, then prepare a structured
          complaint with verified citations.
        </p>
      </header>

      <CaseIntake
        cases={parseCases(cases)}
        defaultState={
          parsedProfile.success
            ? (parsedProfile.data.state_jurisdiction ?? "")
            : ""
        }
      />
    </div>
  );
}
