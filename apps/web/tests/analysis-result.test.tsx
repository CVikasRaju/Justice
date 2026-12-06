import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { AnalysisResult } from "@/components/analysis-result";
import { LEGAL_DISCLAIMER } from "@/lib/legal/disclaimer";
import type { AnalysisResponse } from "@/lib/api/types";

const citation = {
  act_code: "BNS_2023",
  section_number: "318",
  heading: "Cheating",
  canonical_text: "Whoever, by deceiving any person, fraudulently induces.",
  status: "ACTIVE",
  quote_snippet: null,
  cited_subsection: null,
};

function responseWith(
  output: AnalysisResponse["output"],
): AnalysisResponse {
  return {
    state: "ANALYZE",
    clarification_questions: [],
    output,
    verified_citations: [citation],
    citation_verification_passed: true,
    unverified_citations_removed: 1,
    requires_regeneration: false,
    disclaimer: LEGAL_DISCLAIMER,
    model_used: "scripted-test-model",
  };
}

const citizenOutput = {
  role_mode: "citizen" as const,
  plain_language_summary: "This charge is cognizable and non-bailable.",
  rights: ["Article 21 right to life and personal liberty"],
  charge_breakdown: [
    {
      offence: "Cheating",
      section: "BNS 318",
      nature: "Cognizable",
      punishment: "Up to seven years",
    },
  ],
  immediate_steps: ["Keep a copy of the FIR"],
  draft: null,
  citations: [],
  needs_clarification: false,
  clarification_questions: [],
};

const policeOutput = {
  role_mode: "police_io" as const,
  incident_summary: "A vehicle was taken using a forged hire agreement.",
  recommended_sections: ["BNS 318", "BNS 316"],
  compliance_checklist: [
    {
      requirement: "Record the search by audio-video means",
      authority: "BNSS Section 105",
      status: "Pending",
      note: "Applies to every search and seizure.",
    },
  ],
  charge_sheet_gaps: ["No electronic evidence certificate under BSA 63"],
  draft: null,
  citations: [],
  needs_clarification: false,
  clarification_questions: [],
};

describe("analysis result screens", () => {
  it("always renders the persistent legal disclaimer on a citizen answer", () => {
    render(<AnalysisResult response={responseWith(citizenOutput)} />);

    expect(
      screen.getByText(/Legal information, not legal advice/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/This charge is cognizable and non-bailable/),
    ).toBeInTheDocument();
    expect(screen.getByText("BNS_2023 · Section 318")).toBeInTheDocument();
    expect(
      screen.getByText(/1 unverified reference removed before display/),
    ).toBeInTheDocument();
  });

  it("renders the compliance checklist on a police answer", () => {
    render(<AnalysisResult response={responseWith(policeOutput)} />);

    expect(
      screen.getByText(/Record the search by audio-video means/),
    ).toBeInTheDocument();
    expect(screen.getByText(/BNSS Section 105/)).toBeInTheDocument();
    expect(screen.getByText(/BSA 63/)).toBeInTheDocument();
    expect(
      screen.getByText(/Legal information, not legal advice/),
    ).toBeInTheDocument();
  });

  it("warns when an answer still requires regeneration", () => {
    const response = {
      ...responseWith(policeOutput),
      requires_regeneration: true,
    };
    render(<AnalysisResult response={response} />);

    expect(
      screen.getByText(/shown for context only; regenerate before relying on it/),
    ).toBeInTheDocument();
  });

  it("allows copying a generated draft even without a saved case id", () => {
    const response = responseWith({
      ...citizenOutput,
      draft: "To the Station House Officer,\n\nRequesting FIR registration.",
    });
    render(<AnalysisResult response={response} />);

    expect(
      screen.getByRole("button", { name: "Copy draft" }),
    ).toBeEnabled();
    expect(
      screen.queryByRole("button", { name: "Download PDF" }),
    ).not.toBeInTheDocument();
  });
});
