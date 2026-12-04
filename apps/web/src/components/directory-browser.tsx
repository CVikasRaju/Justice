"use client";

import { useEffect, useMemo, useState } from "react";

import type { DirectoryProfile } from "@/lib/api/types";

const ACK_KEY = "nyayasetu.directory.acknowledged.v1";

function unique(values: string[]): string[] {
  return Array.from(new Set(values)).sort((left, right) =>
    left.localeCompare(right),
  );
}

export function DirectoryBrowser({
  advocates,
}: {
  advocates: DirectoryProfile[];
}) {
  const [acknowledged, setAcknowledged] = useState(false);
  const [confirmed, setConfirmed] = useState(false);
  const [officeState, setOfficeState] = useState("");
  const [city, setCity] = useState("");
  const [court, setCourt] = useState("");
  const [language, setLanguage] = useState("");
  const [practiceArea, setPracticeArea] = useState("");

  useEffect(() => {
    try {
      setAcknowledged(window.sessionStorage.getItem(ACK_KEY) === "true");
    } catch {
      setAcknowledged(false);
    }
  }, []);

  const options = useMemo(
    () => ({
      states: unique(advocates.map((advocate) => advocate.office_state)),
      cities: unique(advocates.map((advocate) => advocate.office_city)),
      courts: unique(advocates.flatMap((advocate) => advocate.courts_practised)),
      languages: unique(
        advocates.flatMap((advocate) => advocate.languages_spoken),
      ),
      practiceAreas: unique(
        advocates.flatMap((advocate) => advocate.practice_areas),
      ),
    }),
    [advocates],
  );

  const results = useMemo(
    () =>
      advocates.filter(
        (advocate) =>
          (officeState === "" || advocate.office_state === officeState) &&
          (city === "" || advocate.office_city === city) &&
          (court === "" || advocate.courts_practised.includes(court)) &&
          (language === "" || advocate.languages_spoken.includes(language)) &&
          (practiceArea === "" ||
            advocate.practice_areas.includes(practiceArea)),
      ),
    [advocates, city, court, language, officeState, practiceArea],
  );

  if (!acknowledged) {
    return (
      <section
        aria-labelledby="directory-ack-heading"
        className="rounded-2xl border border-slate-300 bg-white p-6"
      >
        <h2
          id="directory-ack-heading"
          className="text-xl font-semibold text-slate-900"
        >
          A self-initiated advocate lookup
        </h2>
        <div className="mt-3 space-y-3 text-sm leading-relaxed text-slate-700">
          <p>
            This is a neutral, non-promotional directory of advocates who hold a
            verified State Bar Council enrolment number. It exists so that a person
            can look up an advocate of their own accord.
          </p>
          <p>
            No advocate listed here has contacted, solicited or marketed to you
            through NyayaSetu AI. No fee has been paid for a listing, placement,
            ranking, badge or referral. The directory shows no scores, client
            endorsements or paid promotion, in line with Bar Council of India
            Rule 36.
          </p>
          <p>
            NyayaSetu AI does not recommend, endorse or rank any advocate. The
            information shown is provided by the advocate and should be verified
            with the relevant State Bar Council.
          </p>
        </div>

        <label className="mt-5 flex gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 text-sm text-amber-950">
          <input
            type="checkbox"
            checked={confirmed}
            onChange={(event) => setConfirmed(event.target.checked)}
            className="mt-0.5 h-4 w-4"
          />
          <span>
            I am looking up an advocate of my own accord and understand that
            nothing here is a solicitation or a recommendation.
          </span>
        </label>

        <button
          type="button"
          disabled={!confirmed}
          onClick={() => {
            try {
              window.sessionStorage.setItem(ACK_KEY, "true");
            } catch {
              // The acknowledgement still applies to this page view.
            }
            setAcknowledged(true);
          }}
          className="mt-4 rounded-lg bg-slate-900 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-50"
        >
          Enter the directory
        </button>
      </section>
    );
  }

  return (
    <div className="space-y-5">
      <section className="rounded-2xl border border-slate-200 bg-white p-5">
        <h2 className="text-lg font-semibold text-slate-900">
          Objective filters only
        </h2>
        <p className="mt-1 text-xs text-slate-500">
          No scores, client endorsements, promoted listings, paid placement or
          per-lead fees are shown or sold anywhere in this directory.
        </p>

        <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <div>
            <label
              htmlFor="directory-state"
              className="block text-xs font-medium text-slate-700"
            >
              State
            </label>
            <select
              id="directory-state"
              value={officeState}
              onChange={(event) => setOfficeState(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm"
            >
              <option value="">Any state</option>
              {options.states.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="directory-city"
              className="block text-xs font-medium text-slate-700"
            >
              City
            </label>
            <select
              id="directory-city"
              value={city}
              onChange={(event) => setCity(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm"
            >
              <option value="">Any city</option>
              {options.cities.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="directory-court"
              className="block text-xs font-medium text-slate-700"
            >
              Court
            </label>
            <select
              id="directory-court"
              value={court}
              onChange={(event) => setCourt(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm"
            >
              <option value="">Any court</option>
              {options.courts.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="directory-language"
              className="block text-xs font-medium text-slate-700"
            >
              Language
            </label>
            <select
              id="directory-language"
              value={language}
              onChange={(event) => setLanguage(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm"
            >
              <option value="">Any language</option>
              {options.languages.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label
              htmlFor="directory-practice"
              className="block text-xs font-medium text-slate-700"
            >
              Practice area
            </label>
            <select
              id="directory-practice"
              value={practiceArea}
              onChange={(event) => setPracticeArea(event.target.value)}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-2 py-2 text-sm"
            >
              <option value="">Any practice area</option>
              {options.practiceAreas.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      <p className="text-sm text-slate-600" role="status">
        {results.length} verified advocate
        {results.length === 1 ? "" : "s"} match these objective filters.
      </p>

      {results.length === 0 ? (
        <p className="rounded-2xl border border-slate-200 bg-white p-5 text-sm text-slate-600">
          No verified advocate matches these filters.
        </p>
      ) : (
        <ul className="grid gap-4 md:grid-cols-2">
          {results.map((advocate) => (
            <li
              key={`${advocate.enrolment_number}-${advocate.office_city}`}
              className="rounded-2xl border border-slate-200 bg-white p-5"
            >
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-base font-semibold text-slate-900">
                  {advocate.full_name}
                </h3>
                <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-800">
                  Enrolment verified
                </span>
              </div>
              <dl className="mt-3 space-y-2 text-sm text-slate-700">
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Bar Council
                  </dt>
                  <dd>
                    {advocate.bar_council_state} · Enrolment{" "}
                    {advocate.enrolment_number} ({advocate.enrolment_year})
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Office
                  </dt>
                  <dd>
                    {advocate.office_city}, {advocate.office_state}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Qualifications
                  </dt>
                  <dd>{advocate.qualifications}</dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Practice areas
                  </dt>
                  <dd>{advocate.practice_areas.join(", ")}</dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Courts and languages
                  </dt>
                  <dd>
                    {advocate.courts_practised.join(", ")} ·{" "}
                    {advocate.languages_spoken.join(", ")}
                  </dd>
                </div>
                <div>
                  <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Contact
                  </dt>
                  <dd>
                    {advocate.contact_email}
                    {advocate.contact_phone ? ` · ${advocate.contact_phone}` : ""}
                  </dd>
                </div>
              </dl>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
