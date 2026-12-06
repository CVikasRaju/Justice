import type { ReactNode } from "react";

import { LegalDisclaimer } from "@/components/legal-disclaimer";

interface WorkspaceShellProps {
  role: string;
  name: string;
  homePath: string;
  signOut: () => Promise<void>;
  children: ReactNode;
}

function roleLabel(role: string): string {
  if (role === "advocate") {
    return "Advocate";
  }
  if (role === "student") {
    return "Law student";
  }
  if (role === "police_io" || role === "police_admin") {
    return "Police";
  }
  if (role === "platform_admin") {
    return "Platform admin";
  }
  return "Citizen";
}

export function WorkspaceShell({
  role,
  name,
  homePath,
  signOut,
  children,
}: WorkspaceShellProps) {
  return (
    <div className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-5 pb-16 pt-6 sm:px-8">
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
              {name} · {roleLabel(role)}
            </p>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-sm font-medium text-slate-600">
          <nav aria-label="Workspace" className="flex flex-wrap gap-4">
            <a className="hover:text-slate-900" href={homePath}>
              Workspace
            </a>
            <a className="hover:text-slate-900" href="/directory">
              Advocate directory
            </a>
            <a className="hover:text-slate-900" href="/pricing">
              Plans &amp; billing
            </a>
            <a className="hover:text-slate-900" href="/privacy">
              Privacy Center
            </a>
          </nav>
          <form action={signOut}>
            <button
              type="submit"
              className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:border-slate-400"
            >
              Sign out
            </button>
          </form>
        </div>
      </header>

      <div className="flex-1 py-8">{children}</div>

      <footer className="mt-8 space-y-3 border-t border-slate-200 pt-6">
        <LegalDisclaimer />
        <p className="text-xs text-slate-500">
          © 2026 NyayaSetu AI. DPDP Act, 2023 aligned · BCI Rule 36 compliant
          directory.
        </p>
      </footer>
    </div>
  );
}
