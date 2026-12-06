import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { CaseIntake } from "@/components/case-intake";

const navigation = vi.hoisted(() => ({
  replace: vi.fn(),
  refresh: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
}));

const citizenOutput = {
  role_mode: "citizen",
  plain_language_summary: "The refusal to register an FIR is reviewable.",
  rights: ["Article 21 right to a fair procedure"],
  charge_breakdown: [],
  immediate_steps: ["Send a written complaint to the Superintendent of Police"],
  draft: null,
  citations: [],
  needs_clarification: false,
  clarification_questions: [],
};

function response(body: unknown): Response {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as Response;
}

describe("citizen intake and clarification", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    navigation.refresh.mockClear();
  });

  it("asks for missing facts, then returns a full result for the same case", async () => {
    const user = userEvent.setup({ delay: null });
    vi.mocked(fetch)
      .mockResolvedValueOnce(response({ id: "8d3c7f26-1c1c-4b1f-9b1a-1c9a4c7e1f22" }))
      .mockResolvedValueOnce(
        response({
          state: "CLARIFY",
          clarification_questions: [
            "Has an FIR been registered, and at which police station?",
          ],
          output: null,
          verified_citations: [],
          citation_verification_passed: false,
          unverified_citations_removed: 0,
          requires_regeneration: false,
          disclaimer: "Legal information only.",
          model_used: "scripted-test-model",
        }),
      )
      .mockResolvedValueOnce(
        response({
          state: "ANALYZE",
          clarification_questions: [],
          output: citizenOutput,
          verified_citations: [],
          citation_verification_passed: true,
          unverified_citations_removed: 0,
          requires_regeneration: false,
          disclaimer:
            "Legal information and drafting assistance only. Verify with an advocate.",
          model_used: "scripted-test-model",
        }),
      );

    render(<CaseIntake cases={[]} defaultState="Karnataka" />);

    await user.click(screen.getByLabelText("Short case title"));
    await user.paste("FIR refusal at Indiranagar");
    await user.click(screen.getByLabelText("What happened?"));
    await user.paste(
      "The police refused to register my FIR and did not give me a reason.",
    );
    await user.click(
      screen.getByRole("button", { name: "Create case and analyse" }),
    );

    expect(
      await screen.findByText(/A few facts are still missing/),
    ).toBeInTheDocument();
    await user.click(
      screen.getByLabelText(
        "Has an FIR been registered, and at which police station?",
      ),
    );
    await user.paste("No FIR has been registered yet.");
    await user.click(
      screen.getByRole("button", { name: "Answer and continue" }),
    );

    expect(
      await screen.findByText(/Legal information, not legal advice/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Send a written complaint to the Superintendent/),
    ).toBeInTheDocument();

    const analyzeCalls = vi
      .mocked(fetch)
      .mock.calls.filter(([url]) => url === "/api/v1/analysis/analyze");
    expect(analyzeCalls).toHaveLength(2);
    const firstBody = JSON.parse(
      String((analyzeCalls[0]?.[1] as RequestInit).body),
    ) as Record<string, unknown>;
    expect(firstBody.case_id).toBe(
      "8d3c7f26-1c1c-4b1f-9b1a-1c9a4c7e1f22",
    );
    const secondBody = JSON.parse(
      String((analyzeCalls[1]?.[1] as RequestInit).body),
    ) as Record<string, unknown>;
    expect(secondBody.clarification_answers).toEqual({
      "Has an FIR been registered, and at which police station?":
        "No FIR has been registered yet.",
    });
    expect(navigation.refresh).toHaveBeenCalled();
  });

  it("rejects an oversized or wrong-type document before any request", async () => {
    const { validateUpload } = await import("@/lib/api/client");

    expect(
      validateUpload({ size: 2048, type: "application/pdf" }),
    ).toBeNull();
    expect(
      validateUpload({ size: 2048, type: "application/zip" }),
    ).toMatch(/PDF, JPEG and PNG/);
    expect(
      validateUpload({ size: 11 * 1024 * 1024, type: "application/pdf" }),
    ).toMatch(/10 MB/);
    expect(validateUpload({ size: 0, type: "image/png" })).toMatch(/empty/);
  });
});
