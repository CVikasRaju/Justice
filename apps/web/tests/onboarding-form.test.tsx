import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { OnboardingForm } from "@/components/onboarding-form";

const navigation = vi.hoisted(() => ({
  replace: vi.fn(),
  refresh: vi.fn(),
}));

vi.mock("next/navigation", () => ({
  useRouter: () => navigation,
}));

function okResponse(): Response {
  return {
    ok: true,
    status: 200,
    json: async () => ({}),
  } as Response;
}

describe("DPDP onboarding", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    navigation.replace.mockClear();
    navigation.refresh.mockClear();
  });

  it("starts with every consent unchecked and blocks without adult confirmation", async () => {
    const user = userEvent.setup({ delay: null });
    render(<OnboardingForm defaultName="" noticeVersion="2026-12-01" />);

    expect(
      screen.getByRole("checkbox", { name: /Account creation and security/ }),
    ).not.toBeChecked();
    expect(
      screen.getByRole("checkbox", { name: /Legal case processing/ }),
    ).not.toBeChecked();
    expect(
      screen.getByRole("checkbox", { name: /Document OCR/ }),
    ).not.toBeChecked();
    expect(
      screen.getByRole("checkbox", { name: /18 years of age or older/ }),
    ).not.toBeChecked();

    await user.type(screen.getByLabelText("Full name"), "Asha Rao");
    await user.click(
      screen.getByRole("checkbox", { name: /Account creation and security/ }),
    );
    await user.click(
      screen.getByRole("button", { name: "Save and enter workspace" }),
    );

    expect(
      screen.getByText(/confirm that you are 18 or older/),
    ).toBeInTheDocument();
    expect(fetch).not.toHaveBeenCalled();
  });

  it("saves the profile, then records unbundled consent", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(okResponse())
      .mockResolvedValueOnce(okResponse());

    render(<OnboardingForm defaultName="Asha Rao" noticeVersion="2026-12-01" />);

    await userEvent.click(
      screen.getByRole("checkbox", { name: /18 years of age or older/ }),
    );
    await userEvent.click(
      screen.getByRole("checkbox", { name: /Account creation and security/ }),
    );
    await userEvent.click(
      screen.getByRole("checkbox", { name: /Legal case processing/ }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Save and enter workspace" }),
    );

    await waitFor(() => {
      expect(fetch).toHaveBeenCalledTimes(2);
    });

    const profileCall = vi.mocked(fetch).mock.calls[0];
    expect(profileCall?.[0]).toBe("/api/v1/profile/onboarding");
    const profileBody = JSON.parse(
      String((profileCall?.[1] as RequestInit).body),
    ) as Record<string, unknown>;
    expect(profileBody.role).toBe("citizen");
    expect(profileBody.is_adult_confirmed).toBe(true);
    expect(profileBody.full_name).toBe("Asha Rao");

    const consentCall = vi.mocked(fetch).mock.calls[1];
    expect(consentCall?.[0]).toBe("/api/v1/privacy/consent");
    const consentBody = JSON.parse(
      String((consentCall?.[1] as RequestInit).body),
    ) as {
      notice_version: string;
      purposes: { purpose_code: string; consented: boolean }[];
    };
    expect(consentBody.notice_version).toBe("2026-12-01");
    expect(consentBody.purposes).toEqual([
      { purpose_code: "ACCOUNT_AUTH", consented: true },
      { purpose_code: "LEGAL_CASE_PROCESSING", consented: true },
      { purpose_code: "DOCUMENT_OCR", consented: false },
    ]);
    expect(JSON.stringify(consentBody)).not.toContain("platform_admin");
    expect(JSON.stringify(consentBody)).not.toContain("police_admin");
    expect(navigation.replace).toHaveBeenCalledWith("/citizen");
  });

  it("records the selected self-service role without administrative options", async () => {
    vi.mocked(fetch)
      .mockResolvedValueOnce(okResponse())
      .mockResolvedValueOnce(okResponse());

    render(<OnboardingForm defaultName="" noticeVersion="2026-12-01" />);

    await userEvent.type(screen.getByLabelText("Full name"), "Asha Rao");
    await userEvent.click(
      screen.getByRole("checkbox", { name: /18 years of age or older/ }),
    );
    await userEvent.click(
      screen.getByRole("checkbox", { name: /Account creation and security/ }),
    );
    await userEvent.click(
      screen.getByRole("radio", { name: /Advocate/ }),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Save and enter workspace" }),
    );

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
    const profileCall = vi.mocked(fetch).mock.calls[0];
    const profileBody = JSON.parse(
      String((profileCall?.[1] as RequestInit).body),
    ) as Record<string, unknown>;
    expect(profileBody.role).toBe("advocate");
    expect(navigation.replace).toHaveBeenCalledWith("/advocate");
    expect(
      screen.queryByRole("radio", { name: /Platform admin/ }),
    ).not.toBeInTheDocument();
  });

  it("shows the standalone notice with withdrawal rights", () => {
    render(<OnboardingForm defaultName="" noticeVersion="2026-12-01" />);

    expect(
      screen.getByRole("heading", {
        name: "Privacy and data processing notice",
      }),
    ).toBeInTheDocument();
    expect(screen.getByText(/Notice version 2026-12-01/)).toBeInTheDocument();
    expect(screen.getAllByText(/Privacy Center/).length).toBeGreaterThan(0);
  });
});
