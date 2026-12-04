import { redirect } from "next/navigation";
import type { ReactNode } from "react";

import { WorkspaceShell } from "@/components/workspace-shell";
import { homePathForRole } from "@/lib/api/guards";
import { createSupabaseServerClient } from "@/lib/supabase/server";
import { signOutAction } from "./actions";

export const dynamic = "force-dynamic";

export default async function WorkspaceLayout({
  children,
}: Readonly<{ children: ReactNode }>) {
  const supabase = await createSupabaseServerClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    redirect("/auth/sign-in");
  }

  const { data: profile } = await supabase
    .from("profiles")
    .select("role, full_name, is_adult_confirmed")
    .eq("id", user.id)
    .maybeSingle();

  if (!profile || profile.is_adult_confirmed !== true) {
    redirect("/onboarding");
  }

  return (
    <WorkspaceShell
      role={String(profile.role)}
      name={String(profile.full_name)}
      homePath={homePathForRole(profile.role)}
      signOut={signOutAction}
    >
      {children}
    </WorkspaceShell>
  );
}
