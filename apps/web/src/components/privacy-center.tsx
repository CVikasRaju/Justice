"use client";

import { useMemo, useState } from "react";

import { createSupabaseBrowserClient } from "@/lib/supabase/client";
import type { ConsentRecord } from "@/lib/api/types";

const PURPOSE_LABELS: Record<string, string> = {
  ACCOUNT_AUTH: "Account creation and security",
  LEGAL_CASE_PROCESSING: "Legal case processing",
  DOCUMENT_OCR: "Document OCR",
};

const PURPOSE_ORDER = [
  "ACCOUNT_AUTH",
  "LEGAL_CASE_PROCESSING",
  "DOCUMENT_OCR",
];

interface PrivacyCenterProps {
  records: ConsentRecord[];
  noticeVersion: string;
  grievanceOfficer?: { name: string; email: string } | null;
}

export function PrivacyCenter({
  records,
  noticeVersion,
  grievanceOfficer = null,
}: PrivacyCenterProps) {
  const [history, setHistory] = useState(records);
  const [pendingPurpose, setPendingPurpose] = useState<string | null>(null);
  const [confirmText, setConfirmText] = useState("");
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const latest = useMemo(() => {
    const map = new Map<string, ConsentRecord>();
    for (const record of history) {
      if (!map.has(record.purpose_code)) {
        map.set(record.purpose_code, record);
      }
    }
    return map;
  }, [history]);

  const activePurposes = PURPOSE_ORDER.filter((purpose) =>
    latest.has(purpose),
  );

  async function withdraw(purpose: string) {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const purposes = activePurposes.map((code) => {
        const record = latest.get(code);
        const isActive =
          code === purpose
            ? false
            : Boolean(record?.consented) && record?.withdrawn_at === null;
        return { purpose_code: code, consented: isActive };
      });

      const response = await fetch("/api/v1/privacy/consent", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          notice_version: noticeVersion,
          purposes,
        }),
      });

      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as {
          detail?: string;
        };
        throw new Error(body.detail ?? "The withdrawal could not be recorded");
      }

      const now = new Date().toISOString();
      setHistory((current) => [
        {
          purpose_code: purpose,
          consented: false,
          consented_at: now,
          withdrawn_at: now,
          notice_version: noticeVersion,
        },
        ...current,
      ]);
      setPendingPurpose(null);
      setMessage(
        `Consent withdrawn for ${
          PURPOSE_LABELS[purpose] ?? purpose
        }. Processing for that purpose stops immediately.`,
      );
    } catch (withdrawError) {
      setError(
        withdrawError instanceof Error
          ? withdrawError.message
          : "The withdrawal could not be recorded",
      );
    } finally {
      setBusy(false);
    }
  }

  async function exportData() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const response = await fetch("/api/v1/privacy/export");
      if (!response.ok) {
        throw new Error("Your data export could not be generated");
      }
      const data: unknown = await response.json();
      const blob = new Blob([JSON.stringify(data, null, 2)], {
        type: "application/json",
      });
      const url = URL.createObjectURL(blob);
      const anchor = document.createElement("a");
      anchor.href = url;
      anchor.download = "nyayasetu-data-export.json";
      document.body.appendChild(anchor);
      anchor.click();
      anchor.remove();
      URL.revokeObjectURL(url);
      setMessage("Your data export has been downloaded.");
    } catch (exportError) {
      setError(
        exportError instanceof Error
          ? exportError.message
          : "Your data export could not be generated",
      );
    } finally {
      setBusy(false);
    }
  }

  async function eraseAccount() {
    if (confirmText !== "ERASE") {
      setError('Type ERASE in capitals to confirm the deletion.');
      return;
    }
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const response = await fetch("/api/v1/privacy/erase-account", {
        method: "DELETE",
      });
      if (!response.ok) {
        const body = (await response.json().catch(() => ({}))) as {
          detail?: string;
        };
        throw new Error(body.detail ?? "The account could not be erased");
      }
      await createSupabaseBrowserClient().auth.signOut();
      window.location.assign("/");
    } catch (eraseError) {
      setError(
        eraseError instanceof Error
          ? eraseError.message
          : "The account could not be erased",
      );
      setBusy(false);
    }
  }

  return (
    <div className="space-y-6">
      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-semibold text-slate-900">
          Your consent, purpose by purpose
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Withdrawal is as easy as giving consent. Each purpose is separate, and
          withdrawal stops that processing immediately.
        </p>

        {activePurposes.length === 0 ? (
          <p className="mt-3 text-sm text-slate-600">
            No consent is currently recorded against your account.
          </p>
        ) : (
          <ul className="mt-4 space-y-3">
            {activePurposes.map((purpose) => {
              const record = latest.get(purpose);
              if (!record) {
                return null;
              }
              const active =
                Boolean(record.consented) && record.withdrawn_at === null;
              return (
                <li
                  key={purpose}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 p-4"
                >
                  <div>
                    <p className="text-sm font-semibold text-slate-900">
                      {PURPOSE_LABELS[purpose] ?? purpose}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">
                      {active
                        ? `Consented on ${new Date(
                            record.consented_at,
                          ).toLocaleDateString("en-IN")}`
                        : `Withdrawn on ${new Date(
                            record.withdrawn_at ?? record.consented_at,
                          ).toLocaleDateString("en-IN")}`}
                    </p>
                  </div>

                  {active ? (
                    pendingPurpose === purpose ? (
                      <div className="flex gap-2">
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => void withdraw(purpose)}
                          className="rounded-lg bg-red-700 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
                        >
                          Confirm withdrawal
                        </button>
                        <button
                          type="button"
                          onClick={() => setPendingPurpose(null)}
                          className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700"
                        >
                          Keep consent
                        </button>
                      </div>
                    ) : (
                      <button
                        type="button"
                        onClick={() => setPendingPurpose(purpose)}
                        className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700"
                      >
                        Withdraw consent
                      </button>
                    )
                  ) : (
                    <span className="text-xs font-semibold text-slate-500">
                      Withdrawn
                    </span>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section
        aria-labelledby="grievance-heading"
        className="rounded-2xl border border-slate-200 bg-white p-5"
      >
        <h2
          id="grievance-heading"
          className="text-lg font-semibold text-slate-900"
        >
          Grievance Officer
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Under the DPDP Rules, 2025 (Rule 9), you may raise a grievance about
          how your personal data is handled. This is the designated channel for
          grievance redressal.
        </p>
        {grievanceOfficer ? (
          <dl className="mt-3 space-y-1 text-sm text-slate-700">
            <div className="flex flex-wrap gap-2">
              <dt className="font-semibold">Name:</dt>
              <dd>{grievanceOfficer.name}</dd>
            </div>
            <div className="flex flex-wrap gap-2">
              <dt className="font-semibold">Email:</dt>
              <dd>
                <a
                  className="underline"
                  href={`mailto:${grievanceOfficer.email}`}
                >
                  {grievanceOfficer.email}
                </a>
              </dd>
            </div>
          </dl>
        ) : (
          <p className="mt-3 text-sm text-slate-600">
            Grievance Officer contact details are not configured in this
            environment.
          </p>
        )}
      </section>

      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-semibold text-slate-900">
          Your data and rights
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Export every record held about you, or erase your account and its legal
          data. Billing records required by tax law and the anonymized audit log
          are retained without your personal data.
        </p>

        <div className="mt-4 flex flex-wrap gap-3">
          <button
            type="button"
            disabled={busy}
            onClick={() => void exportData()}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-semibold text-slate-800 disabled:opacity-60"
          >
            Export my data
          </button>
        </div>

        <div className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4">
          <p className="text-sm font-semibold text-red-900">
            Erase my account
          </p>
          <p className="mt-1 text-xs text-red-800">
            This deletes your profile, cases, documents and analyses. It cannot be
            undone. Type ERASE to confirm.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <input
              aria-label="Type ERASE to confirm account deletion"
              value={confirmText}
              onChange={(event) => setConfirmText(event.target.value)}
              className="rounded-lg border border-red-300 bg-white px-3 py-2 text-sm"
            />
            <button
              type="button"
              disabled={busy || confirmText !== "ERASE"}
              onClick={() => void eraseAccount()}
              className="rounded-lg bg-red-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-50"
            >
              Erase account
            </button>
          </div>
        </div>
      </section>

      {message ? (
        <p
          role="status"
          className="rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900"
        >
          {message}
        </p>
      ) : null}
      {error ? (
        <p
          role="alert"
          className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800"
        >
          {error}
        </p>
      ) : null}

      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-semibold text-slate-900">
          Consent history
        </h2>
        {history.length === 0 ? (
          <p className="mt-2 text-sm text-slate-600">
            No consent event has been recorded yet.
          </p>
        ) : (
          <div className="mt-3 overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="py-2 pr-4">Purpose</th>
                  <th className="py-2 pr-4">Decision</th>
                  <th className="py-2 pr-4">Recorded</th>
                  <th className="py-2">Notice</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 text-slate-700">
                {history.map((record, index) => (
                  <tr key={`${record.purpose_code}-${record.consented_at}-${index}`}>
                    <td className="py-2 pr-4">
                      {PURPOSE_LABELS[record.purpose_code] ?? record.purpose_code}
                    </td>
                    <td className="py-2 pr-4">
                      {record.consented ? "Given" : "Withdrawn"}
                    </td>
                    <td className="py-2 pr-4">
                      {new Date(record.consented_at).toLocaleString("en-IN")}
                    </td>
                    <td className="py-2">{record.notice_version}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}
