"use client";

import { useEffect, useState } from "react";

export interface ComplianceSourceItem {
  section_number: string;
  heading: string;
  content: string;
}

const STORAGE_KEY = "nyayasetu.bnss.checklist";

function loadState(): Record<string, boolean> {
  if (typeof window === "undefined") {
    return {};
  }
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return {};
    }
    const parsed: unknown = JSON.parse(raw);
    if (!parsed || typeof parsed !== "object") {
      return {};
    }
    return Object.fromEntries(
      Object.entries(parsed as Record<string, unknown>).map(([key, value]) => [
        key,
        value === true,
      ]),
    );
  } catch {
    return {};
  }
}

export function ComplianceChecklist({
  items,
}: {
  items: ComplianceSourceItem[];
}) {
  const [checked, setChecked] = useState<Record<string, boolean>>({});

  useEffect(() => {
    setChecked(loadState());
  }, []);

  function toggle(section: string) {
    setChecked((current) => {
      const next = { ...current, [section]: !current[section] };
      try {
        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
      } catch {
        // A blocked storage quota must not break the checklist.
      }
      return next;
    });
  }

  const completed = items.filter((item) => checked[item.section_number]).length;
  const percent =
    items.length === 0 ? 0 : Math.round((completed / items.length) * 100);

  return (
    <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">
          BNSS mandatory compliance checklist
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          Each requirement is read from the stored bare Act. Your progress stays on
          this device.
        </p>
      </div>

      {items.length === 0 ? (
        <p className="text-sm text-slate-600">
          The BNSS compliance corpus is unavailable.
        </p>
      ) : (
        <>
          <div>
            <div className="flex items-center justify-between text-xs text-slate-600">
              <span>
                {completed} of {items.length} complete
              </span>
              <span>{percent}%</span>
            </div>
            <div
              role="progressbar"
              aria-valuenow={percent}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label="BNSS checklist progress"
              className="mt-2 h-2 overflow-hidden rounded-full bg-slate-100"
            >
              <div
                className="h-full rounded-full bg-emerald-600"
                style={{ width: `${percent}%` }}
              />
            </div>
          </div>

          <ul className="space-y-3">
            {items.map((item) => (
              <li key={item.section_number}>
                <label className="flex gap-3 rounded-xl border border-slate-200 p-4 text-sm">
                  <input
                    type="checkbox"
                    checked={checked[item.section_number] === true}
                    onChange={() => toggle(item.section_number)}
                    className="mt-0.5 h-4 w-4"
                  />
                  <span>
                    <span className="block font-semibold text-slate-900">
                      BNSS Section {item.section_number} — {item.heading}
                    </span>
                    <span className="mt-1 block text-slate-600">
                      {item.content}
                    </span>
                  </span>
                </label>
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
