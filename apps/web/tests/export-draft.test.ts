// @vitest-environment node

import { describe, expect, it } from "vitest";

import {
  buildDraftDocument,
  draftToPlainText,
} from "@/lib/export/draft";
import { renderDocx } from "@/lib/export/docx";
import { renderPdf } from "@/lib/export/pdf";
import type { AnalysisResponse } from "@/lib/api/types";

function citizenResponse(): AnalysisResponse {
  return {
    state: "ANALYZE",
    clarification_questions: [],
    output: {
      role_mode: "citizen",
      plain_language_summary:
        "Cheating under BNS Section 318 requires a dishonest inducement.",
      rights: ["Article 22 protection against arbitrary arrest"],
      charge_breakdown: [
        {
          offence: "Cheating",
          section: "BNS 318",
          nature: "Cognizable, non-bailable",
          punishment: "Up to seven years",
        },
      ],
      immediate_steps: ["Keep a copy of the FIR"],
      draft: "To the Station House Officer,\n\nI request registration of an FIR.",
      citations: [
        {
          act_code: "BNS",
          section_number: "318",
          quote_snippet: "dishonest inducement",
        },
      ],
      needs_clarification: false,
      clarification_questions: [],
    },
    verified_citations: [
      {
        act_code: "BNS_2023",
        section_number: "318",
        heading: "Cheating",
        canonical_text:
          "Whoever, by deceiving any person, fraudulently induces the person.",
        status: "ACTIVE",
        quote_snippet: "dishonest inducement",
        cited_subsection: null,
      },
    ],
    citation_verification_passed: true,
    unverified_citations_removed: 0,
    requires_regeneration: false,
    disclaimer:
      "Legal information and drafting assistance only. Verify with an advocate.",
    model_used: "scripted-test-model",
  };
}

describe("draft export", () => {
  it("builds a grounded document with the disclaimer and verified citations", () => {
    const document = buildDraftDocument(
      citizenResponse(),
      "Refused FIR at Indiranagar",
    );

    expect(document.title).toContain("Refused FIR at Indiranagar");
    const headings = document.sections.map((section) => section.heading);
    expect(headings).toContain("Plain-language summary");
    expect(headings).toContain("Verified citations");
    expect(headings).toContain("Important notice");

    const text = draftToPlainText(document);
    expect(text).toContain("BNS_2023 · Section 318 — Cheating");
    expect(text).toContain("Verify with an advocate");
  });

  it("renders a real PDF file", async () => {
    const bytes = await renderPdf(
      buildDraftDocument(citizenResponse(), "Refused FIR at Indiranagar"),
    );

    expect(new TextDecoder().decode(bytes.slice(0, 5))).toBe("%PDF-");
    expect(bytes.byteLength).toBeGreaterThan(1000);
  });

  it("renders a real DOCX file", async () => {
    const bytes = await renderDocx(
      buildDraftDocument(citizenResponse(), "Refused FIR at Indiranagar"),
    );

    expect(bytes[0]).toBe(0x50);
    expect(bytes[1]).toBe(0x4b);
    expect(bytes.byteLength).toBeGreaterThan(1000);
  });

  it("keeps the disclaimer when no structured output is stored", async () => {
    const empty: AnalysisResponse = {
      ...citizenResponse(),
      output: null,
    };

    const document = buildDraftDocument(empty, "Empty case");
    expect(document.sections).toHaveLength(1);
    expect(document.sections[0]?.heading).toBe("Important notice");
  });
});
