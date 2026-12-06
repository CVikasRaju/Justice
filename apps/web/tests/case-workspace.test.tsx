import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CaseWorkspace } from "@/components/case-workspace";

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

describe("citizen case workspace", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
  });

  it("links free cases to Case Pack checkout and hides the link once unlocked", () => {
    const { rerender } = render(
      <CaseWorkspace
        caseId="8d3c7f26-1c1c-4b1f-9b1a-1c9a4c7e1f22"
        title="Refused FIR at Indiranagar"
        domain="CRIMINAL"
        jurisdictionState="Karnataka"
        isCasePackUnlocked={false}
        facts={{ jurisdiction_state: "Karnataka" }}
        latest={null}
      />,
    );

    const link = screen.getByRole("link", {
      name: /Unlock Case Pack for OCR & complaint drafting/i,
    });
    expect(link).toHaveAttribute(
      "href",
      "/pricing?case_id=8d3c7f26-1c1c-4b1f-9b1a-1c9a4c7e1f22",
    );

    rerender(
      <CaseWorkspace
        caseId="8d3c7f26-1c1c-4b1f-9b1a-1c9a4c7e1f22"
        title="Refused FIR at Indiranagar"
        domain="CRIMINAL"
        jurisdictionState="Karnataka"
        isCasePackUnlocked
        facts={{ jurisdiction_state: "Karnataka" }}
        latest={null}
      />,
    );

    expect(screen.getByText("Case Pack unlocked")).toBeInTheDocument();
    expect(
      screen.queryByRole("link", { name: /Unlock Case Pack/i }),
    ).not.toBeInTheDocument();
  });

  it("submits complaint builder requests to /api/v1/drafts/generate with case_id", async () => {
    const user = userEvent.setup({ delay: null });
    vi.mocked(fetch).mockResolvedValueOnce(
      jsonResponse({
        state: "ANALYZE",
        clarification_questions: [],
        output: {
          role_mode: "citizen",
          plain_language_summary: "Structured complaint draft prepared.",
          rights: ["BNSS Section 173 right to FIR registration"],
          charge_breakdown: [],
          immediate_steps: ["Submit the signed complaint to the SP."],
          draft: "To the Superintendent of Police,\n\nComplaint regarding FIR refusal.",
          citations: [],
          needs_clarification: false,
          clarification_questions: [],
        },
        verified_citations: [],
        citation_verification_passed: true,
        unverified_citations_removed: 0,
        requires_regeneration: false,
        disclaimer:
          "Legal information and drafting assistance only. Verify with an advocate.",
        model_used: "scripted-test-model",
      }),
    );

    render(
      <CaseWorkspace
        caseId="8d3c7f26-1c1c-4b1f-9b1a-1c9a4c7e1f22"
        title="Refused FIR at Indiranagar"
        domain="CRIMINAL"
        jurisdictionState="Karnataka"
        isCasePackUnlocked
        facts={{ jurisdiction_state: "Karnataka", fir_registered: false }}
        latest={null}
      />,
    );

    await user.click(
      screen.getByRole("button", { name: "Generate complaint draft" }),
    );

    expect(
      await screen.findByText(/Complaint regarding FIR refusal/),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Download PDF" })).toBeEnabled();
    expect(screen.getByRole("button", { name: "Download DOCX" })).toBeEnabled();

    const call = vi.mocked(fetch).mock.calls[0];
    expect(call?.[0]).toBe("/api/v1/drafts/generate");
    expect(JSON.parse(String((call?.[1] as RequestInit).body))).toEqual({
      query: "Draft a structured complaint or formal grievance letter for this incident.",
      facts: { jurisdiction_state: "Karnataka", fir_registered: false },
      case_id: "8d3c7f26-1c1c-4b1f-9b1a-1c9a4c7e1f22",
      clarification_answers: {},
    });
  });
});
