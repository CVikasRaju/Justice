"use client";

import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { homePathForRole } from "@/lib/api/guards";
import { CONSENT_NOTICE_SUMMARY } from "@/lib/legal/disclaimer";

const STATES = [
  "Andhra Pradesh",
  "Arunachal Pradesh",
  "Assam",
  "Bihar",
  "Chhattisgarh",
  "Goa",
  "Gujarat",
  "Haryana",
  "Himachal Pradesh",
  "Jharkhand",
  "Karnataka",
  "Kerala",
  "Madhya Pradesh",
  "Maharashtra",
  "Manipur",
  "Meghalaya",
  "Mizoram",
  "Nagaland",
  "Odisha",
  "Punjab",
  "Rajasthan",
  "Sikkim",
  "Tamil Nadu",
  "Telangana",
  "Tripura",
  "Uttar Pradesh",
  "Uttarakhand",
  "West Bengal",
  "Andaman and Nicobar Islands",
  "Chandigarh",
  "Dadra and Nagar Haveli and Daman and Diu",
  "Delhi",
  "Jammu and Kashmir",
  "Ladakh",
  "Lakshadweep",
  "Puducherry",
];

const LANGUAGES = [
  { code: "en", label: "English" },
  { code: "hi", label: "हिन्दी (Hindi)" },
  { code: "kn", label: "ಕನ್ನಡ (Kannada)" },
];

const ROLES = [
  {
    value: "citizen",
    label: "Citizen",
    detail: "Plain-language rights, notices and complaint drafts.",
  },
  {
    value: "advocate",
    label: "Advocate",
    detail: "Statutory mapping, case strategy and pleadings.",
  },
  {
    value: "student",
    label: "Law student",
    detail: "Repealed-to-active code mapping and case strategy.",
  },
  {
    value: "police_io",
    label: "Police investigating officer",
    detail: "BNS section selection and BNSS compliance.",
  },
];

type Role = "citizen" | "advocate" | "student" | "police_io";

interface OnboardingFormProps {
  defaultName: string;
  noticeVersion: string;
}

export function OnboardingForm({
  defaultName,
  noticeVersion,
}: OnboardingFormProps) {
  const router = useRouter();
  const [fullName, setFullName] = useState(defaultName);
  const [role, setRole] = useState<Role>("citizen");
  const [language, setLanguage] = useState("en");
  const [state, setState] = useState("Karnataka");
  const [city, setCity] = useState("");
  const [adultConfirmed, setAdultConfirmed] = useState(false);
  const [accountConsent, setAccountConsent] = useState(false);
  const [caseConsent, setCaseConsent] = useState(false);
  const [ocrConsent, setOcrConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!adultConfirmed) {
      setError("You must confirm that you are 18 or older to continue.");
      return;
    }
    if (!accountConsent) {
      setError(
        "Consent to account creation and security is required to use NyayaSetu AI.",
      );
      return;
    }

    setBusy(true);
    try {
      const profileResponse = await fetch("/api/v1/profile/onboarding", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: fullName.trim(),
          role,
          preferred_language: language,
          state_jurisdiction: state,
          city: city.trim() || null,
          is_adult_confirmed: true,
        }),
      });

      if (!profileResponse.ok) {
        const body = (await profileResponse.json().catch(() => ({}))) as {
          detail?: string;
        };
        throw new Error(body.detail ?? "The profile could not be saved");
      }

      const consentResponse = await fetch("/api/v1/privacy/consent", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          notice_version: noticeVersion,
          purposes: [
            { purpose_code: "ACCOUNT_AUTH", consented: accountConsent },
            {
              purpose_code: "LEGAL_CASE_PROCESSING",
              consented: caseConsent,
            },
            { purpose_code: "DOCUMENT_OCR", consented: ocrConsent },
          ],
        }),
      });

      if (!consentResponse.ok) {
        const body = (await consentResponse.json().catch(() => ({}))) as {
          detail?: string;
        };
        throw new Error(body.detail ?? "Your consent could not be recorded");
      }

      router.replace(homePathForRole(role));
      router.refresh();
    } catch (submitError) {
      setError(
        submitError instanceof Error
          ? submitError.message
          : "Onboarding could not be completed",
      );
      setBusy(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-8">
      <header className="space-y-2">
        <p className="inline-flex items-center rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-amber-800">
          Onboarding
        </p>
        <h1 className="text-3xl font-semibold tracking-tight text-slate-900">
          Set up your workspace
        </h1>
        <p className="text-sm text-slate-600">
          These fields are required before any AI feature will run. You can change
          your role later; administrative roles are assigned by the platform, never
          by you.
        </p>
      </header>

      <section
        aria-labelledby="privacy-notice-heading"
        className="rounded-2xl border border-slate-300 bg-white p-6"
      >
        <h2
          id="privacy-notice-heading"
          className="text-lg font-semibold text-slate-900"
        >
          Privacy and data processing notice
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          Notice version {noticeVersion} · Digital Personal Data Protection Act,
          2023 and DPDP Rules, 2025
        </p>
        <div className="mt-4 space-y-3 text-sm leading-relaxed text-slate-700">
          <p>{CONSENT_NOTICE_SUMMARY}</p>
          <p>
            <strong>What we store:</strong> your name, role, language and
            jurisdiction; the legal case facts you enter; documents you upload
            with their redacted text; and an append-only access audit log retained
            for at least one year.
          </p>
          <p>
            <strong>Why we store it:</strong> to sign you in, to retrieve
            verified statutory text for your case, and to run OCR only when you
            ask. External models receive only redacted text and never your raw
            identifiers.
          </p>
          <p>
            <strong>Your rights:</strong> you can withdraw any consent, export
            every record held about you, or erase your account at any time from
            the Privacy Center. Withdrawing consent for a purpose stops that
            processing immediately.
          </p>
          <p>
            <strong>Grievance:</strong> use the Privacy Center to raise an access
            or erasure request before approaching the Data Protection Board of
            India.
          </p>
        </div>
      </section>

      <section aria-labelledby="consent-heading" className="space-y-4">
        <h2 id="consent-heading" className="text-lg font-semibold text-slate-900">
          Consent, purpose by purpose
        </h2>
        <p className="text-sm text-slate-600">
          Nothing below is pre-selected. Each purpose is separate and optional
          except account security.
        </p>

        <label className="flex gap-3 rounded-xl border border-slate-200 bg-white p-4 text-sm">
          <input
            type="checkbox"
            name="accountConsent"
            checked={accountConsent}
            onChange={(event) => setAccountConsent(event.target.checked)}
            className="mt-0.5 h-4 w-4"
          />
          <span>
            <span className="font-semibold text-slate-900">
              Account creation and security (required)
            </span>
            <span className="mt-1 block text-slate-600">
              Create and secure my account, authenticate me and record my consent
              history.
            </span>
          </span>
        </label>

        <label className="flex gap-3 rounded-xl border border-slate-200 bg-white p-4 text-sm">
          <input
            type="checkbox"
            name="caseConsent"
            checked={caseConsent}
            onChange={(event) => setCaseConsent(event.target.checked)}
            className="mt-0.5 h-4 w-4"
          />
          <span>
            <span className="font-semibold text-slate-900">
              Legal case processing (needed for AI analysis)
            </span>
            <span className="mt-1 block text-slate-600">
              Store my case facts and run verified statutory retrieval and
              drafting for my case. Without this, AI case features stay blocked.
            </span>
          </span>
        </label>

        <label className="flex gap-3 rounded-xl border border-slate-200 bg-white p-4 text-sm">
          <input
            type="checkbox"
            name="ocrConsent"
            checked={ocrConsent}
            onChange={(event) => setOcrConsent(event.target.checked)}
            className="mt-0.5 h-4 w-4"
          />
          <span>
            <span className="font-semibold text-slate-900">
              Document OCR (optional)
            </span>
            <span className="mt-1 block text-slate-600">
              Extract text from FIRs and notices I upload, strip identifiers
              before any model call and store only the redacted text.
            </span>
          </span>
        </label>
      </section>

      <section aria-labelledby="identity-heading" className="space-y-5">
        <h2
          id="identity-heading"
          className="text-lg font-semibold text-slate-900"
        >
          Your details
        </h2>

        <div>
          <label
            htmlFor="fullName"
            className="block text-sm font-medium text-slate-800"
          >
            Full name
          </label>
          <input
            id="fullName"
            name="fullName"
            required
            minLength={2}
            maxLength={120}
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-slate-500 focus:outline-none"
          />
        </div>

        <fieldset>
          <legend className="text-sm font-medium text-slate-800">
            Your role
          </legend>
          <div className="mt-2 grid gap-3 sm:grid-cols-2">
            {ROLES.map((option) => (
              <label
                key={option.value}
                className="flex cursor-pointer gap-3 rounded-xl border border-slate-200 bg-white p-4 text-sm"
              >
                <input
                  type="radio"
                  name="role"
                  value={option.value}
                  checked={role === option.value}
                  onChange={() => setRole(option.value as Role)}
                  className="mt-0.5 h-4 w-4"
                />
                <span>
                  <span className="block font-semibold text-slate-900">
                    {option.label}
                  </span>
                  <span className="mt-1 block text-slate-600">
                    {option.detail}
                  </span>
                </span>
              </label>
            ))}
          </div>
        </fieldset>

        <div className="grid gap-4 sm:grid-cols-3">
          <div>
            <label
              htmlFor="language"
              className="block text-sm font-medium text-slate-800"
            >
              Preferred language
            </label>
            <select
              id="language"
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {LANGUAGES.map((option) => (
                <option key={option.code} value={option.code}>
                  {option.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="state"
              className="block text-sm font-medium text-slate-800"
            >
              State or Union Territory
            </label>
            <select
              id="state"
              value={state}
              onChange={(event) => setState(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              {STATES.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="city"
              className="block text-sm font-medium text-slate-800"
            >
              City or district (optional)
            </label>
            <input
              id="city"
              name="city"
              maxLength={100}
              value={city}
              onChange={(event) => setCity(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
        </div>

        <label className="flex gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm">
          <input
            type="checkbox"
            name="adultConfirmed"
            checked={adultConfirmed}
            onChange={(event) => setAdultConfirmed(event.target.checked)}
            className="mt-0.5 h-4 w-4"
          />
          <span className="text-amber-950">
            I confirm that I am 18 years of age or older. Minors may not use this
            platform without a verifiable parental consent flow.
          </span>
        </label>
      </section>

      {error ? (
        <p role="alert" className="text-sm text-red-700">
          {error}
        </p>
      ) : null}

      <button
        type="submit"
        disabled={busy}
        className="w-full rounded-lg bg-slate-900 px-4 py-3 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:opacity-60"
      >
        {busy ? "Saving your workspace…" : "Save and enter workspace"}
      </button>
    </form>
  );
}
