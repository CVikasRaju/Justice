"use client";

import { useMemo, useState } from "react";

import type { CrosswalkRow } from "@/lib/api/types";

function actLabel(code: string): string {
  return code.replace(/_/g, " ");
}

interface CrosswalkMapperProps {
  rows: CrosswalkRow[];
}

export function CrosswalkMapper({ rows }: CrosswalkMapperProps) {
  const [direction, setDirection] = useState<"old" | "new">("old");
  const [query, setQuery] = useState("");

  const results = useMemo(() => {
    const needle = query.trim().toLowerCase();
    if (!needle) {
      return rows;
    }
    return rows.filter((row) => {
      const haystack =
        direction === "old"
          ? `${row.old_act_code} ${row.old_section}`
          : `${row.new_act_code} ${row.new_section}`;
      return haystack.toLowerCase().includes(needle);
    });
  }, [direction, query, rows]);

  return (
    <section className="space-y-4 rounded-2xl border border-slate-200 bg-white p-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-900">
          Repealed ↔ active code mapper
        </h2>
        <p className="mt-1 text-sm text-slate-600">
          IPC ↔ BNS, CrPC ↔ BNSS and Evidence Act ↔ BSA, from the stored
          cross-walk table.
        </p>
      </div>

      <div className="flex flex-wrap items-end gap-3">
        <div>
          <label
            htmlFor="crosswalk-direction"
            className="block text-xs font-medium text-slate-700"
          >
            Search by
          </label>
          <select
            id="crosswalk-direction"
            value={direction}
            onChange={(event) =>
              setDirection(event.target.value as "old" | "new")
            }
            className="mt-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="old">Repealed code (IPC, CrPC, IEA)</option>
            <option value="new">Active code (BNS, BNSS, BSA)</option>
          </select>
        </div>
        <div className="min-w-[16rem] flex-1">
          <label
            htmlFor="crosswalk-query"
            className="block text-xs font-medium text-slate-700"
          >
            Section or article
          </label>
          <input
            id="crosswalk-query"
            value={query}
            onChange={(event) => setQuery(event.target.value)}
            placeholder="e.g. 420 or 318"
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
      </div>

      <p className="text-xs text-slate-500" role="status">
        {results.length} mapping{results.length === 1 ? "" : "s"} shown
      </p>

      {results.length === 0 ? (
        <p className="text-sm text-slate-600">
          No stored mapping matches that search.
        </p>
      ) : (
        <ul className="space-y-3">
          {results.map((row) => (
            <li
              key={`${row.old_act_code}-${row.old_section}-${row.new_act_code}-${row.new_section}`}
              className="rounded-xl border border-slate-200 p-4"
            >
              <p className="text-sm font-semibold text-slate-900">
                {actLabel(row.old_act_code)} {row.old_section} →{" "}
                {actLabel(row.new_act_code)} {row.new_section}
              </p>
              <p className="mt-2 text-sm text-slate-700">
                {row.change_summary}
              </p>
              {row.punishment_delta ? (
                <p className="mt-2 text-xs text-slate-600">
                  <span className="font-semibold text-slate-800">
                    Punishment change:{" "}
                  </span>
                  {row.punishment_delta}
                </p>
              ) : null}
              {row.procedural_delta ? (
                <p className="mt-1 text-xs text-slate-600">
                  <span className="font-semibold text-slate-800">
                    Procedural change:{" "}
                  </span>
                  {row.procedural_delta}
                </p>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
