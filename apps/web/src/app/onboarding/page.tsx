import { redirect } from "next/navigation";

import { OnboardingForm } from "@/components/onboarding-form";
import { homePathForRole } from "@/lib/api/guards";
import { getPublicEnv } from "@/lib/env";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function OnboardingPage() {
  const supabase = await createSupabaseServerClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/auth/sign-in?next=/onboarding");
  }

  const { data: profile } = await supabase
    .from("profiles")
    .select("full_name, role, is_adult_confirmed")
    .eq("id", user.id)
    .maybeSingle();

  const { data: consents } = await supabase
    .from("consent_records")
    .select("purpose_code, consented, consented_at, withdrawn_at")
    .eq("user_id", user.id)
    .order("consented_at", { ascending: false });

  const latest = new Map<string, boolean>();
  for (const row of consents ?? []) {
    const purpose = String(row.purpose_code);
    if (!latest.has(purpose)) {
      latest.set(
        purpose,
        Boolean(row.consented) && row.withdrawn_at === null,
      );
    }
  }

  if (
    profile?.is_adult_confirmed === true &&
    latest.get("LEGAL_CASE_PROCESSING") === true
  ) {
    redirect(homePathForRole(profile.role));
  }

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-3xl flex-col px-5 py-10 sm:px-8">
      <OnboardingForm
        defaultName={profile?.full_name ?? ""}
        noticeVersion={getPublicEnv().NEXT_PUBLIC_CONSENT_NOTICE_VERSION}
      />
    </main>
  );
}
