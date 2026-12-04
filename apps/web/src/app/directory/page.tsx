import Link from "next/link";

import { DirectoryBrowser } from "@/components/directory-browser";
import { LegalDisclaimer } from "@/components/legal-disclaimer";
import { parseDirectory } from "@/lib/api/rows";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

export const metadata = {
  title: "Advocate directory",
  description:
    "A neutral, non-promotional lookup of advocates with a verified State Bar Council enrolment number.",
};

export default async function DirectoryPage() {
  const supabase = await createSupabaseServerClient();

  const { data } = await supabase
    .from("advocate_directory")
    .select(
      "full_name, bar_council_state, enrolment_number, enrolment_year, qualifications, practice_areas, courts_practised, languages_spoken, office_city, office_state, contact_email, contact_phone",
    )
    .eq("is_verified", true)
    .eq("is_listed", true)
    .order("full_name");

  return (
    <main className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-5 pb-16 pt-6 sm:px-8">
      <header className="flex flex-col gap-4 border-b border-slate-200 pb-5 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <span
            aria-hidden="true"
            className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-lg font-semibold text-amber-300"
          >
            NS
          </span>
          <div>
            <p className="text-base font-semibold tracking-tight text-slate-900">
              NyayaSetu AI
            </p>
            <p className="text-xs text-slate-500">
              Neutral advocate directory · BCI Rule 36
            </p>
          </div>
        </div>
        <nav
          aria-label="Directory"
          className="flex flex-wrap gap-4 text-sm font-medium text-slate-600"
        >
          <Link className="hover:text-slate-900" href="/">
            Home
          </Link>
          <Link className="hover:text-slate-900" href="/auth/sign-in">
            Sign in
          </Link>
        </nav>
      </header>

      <div className="flex-1 space-y-6 py-8">
        <div className="max-w-2xl">
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Advocate directory
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Verified State Bar Council enrolment numbers, published areas of
            practice and office details. Nothing here is ranked, promoted or sold.
          </p>
        </div>

        <DirectoryBrowser advocates={parseDirectory(data)} />
      </div>

      <footer className="mt-8 space-y-3 border-t border-slate-200 pt-6">
        <LegalDisclaimer />
        <p className="text-xs text-slate-500">
          © 2026 NyayaSetu AI. BCI Rule 36 compliant directory · DPDP Act, 2023
          aligned.
        </p>
      </footer>
    </main>
  );
}
