import { PrivacyCenter } from "@/components/privacy-center";
import { LegalDisclaimer } from "@/components/legal-disclaimer";
import { getPublicEnv } from "@/lib/env";
import { parseConsents } from "@/lib/api/rows";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export default async function PrivacyPage() {
  const supabase = await createSupabaseServerClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    return null;
  }

  const { data: consents } = await supabase
    .from("consent_records")
    .select("purpose_code, consented, consented_at, withdrawn_at, notice_version")
    .eq("user_id", user.id)
    .order("consented_at", { ascending: false });

  const records = parseConsents(consents);
  const env = getPublicEnv();
  const grievanceOfficer =
    env.NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME &&
    env.NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL
      ? {
          name: env.NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME,
          email: env.NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL,
        }
      : null;

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Privacy Center
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Review every consent you have given, withdraw any of them as easily as
          you gave it, export your data or erase your account.
        </p>
      </header>

      <LegalDisclaimer compact />

      <PrivacyCenter
        records={records}
        noticeVersion={env.NEXT_PUBLIC_CONSENT_NOTICE_VERSION}
        grievanceOfficer={grievanceOfficer}
      />
    </div>
  );
}
