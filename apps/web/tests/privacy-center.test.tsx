import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { PrivacyCenter } from "@/components/privacy-center";
import type { ConsentRecord } from "@/lib/api/types";

const supabase = vi.hoisted(() => ({
  auth: { signOut: vi.fn() },
}));

vi.mock("@/lib/supabase/client", () => ({
  createSupabaseBrowserClient: () => supabase,
}));

const records: ConsentRecord[] = [
  {
    purpose_code: "LEGAL_CASE_PROCESSING",
    consented: true,
    consented_at: "2026-12-01T10:00:00Z",
    withdrawn_at: null,
    notice_version: "2026-12-01",
  },
  {
    purpose_code: "ACCOUNT_AUTH",
    consented: true,
    consented_at: "2026-12-01T09:59:00Z",
    withdrawn_at: null,
    notice_version: "2026-12-01",
  },
];

function okResponse(body: unknown = {}): Response {
  return {
    ok: true,
    status: 200,
    json: async () => body,
  } as Response;
}

function mockLocation(): { assign: ReturnType<typeof vi.fn> } {
  const location = { assign: vi.fn() };
  Object.defineProperty(window, "location", {
    configurable: true,
    value: location,
  });
  return location;
}

describe("DPDP Privacy Center", () => {
  beforeEach(() => {
    vi.stubGlobal("fetch", vi.fn());
    supabase.auth.signOut.mockReset();
  });

  it("withdraws one purpose while keeping the others intact", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(okResponse([]));

    render(<PrivacyCenter records={records} noticeVersion="2026-12-01" />);

    expect(
      screen.getAllByText("Account creation and security").length,
    ).toBeGreaterThan(0);

    const withdrawButtons = screen.getAllByRole("button", {
      name: "Withdraw consent",
    });
    await userEvent.click(withdrawButtons[0]!);
    await userEvent.click(
      screen.getByRole("button", { name: "Confirm withdrawal" }),
    );

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const call = vi.mocked(fetch).mock.calls[0];
    expect(call?.[0]).toBe("/api/v1/privacy/consent");
    const body = JSON.parse(String((call?.[1] as RequestInit).body)) as {
      notice_version: string;
      purposes: { purpose_code: string; consented: boolean }[];
    };
    expect(body.notice_version).toBe("2026-12-01");
    expect(body.purposes).toEqual([
      { purpose_code: "ACCOUNT_AUTH", consented: false },
      { purpose_code: "LEGAL_CASE_PROCESSING", consented: true },
    ]);
    expect(
      await screen.findByText(/Consent withdrawn for Account creation/),
    ).toBeInTheDocument();
  });

  it("exports every record held about the user", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      okResponse({ profile: { role: "citizen" }, cases: [] }),
    );

    const createObjectURL = vi.fn(() => "blob:export");
    const revokeObjectURL = vi.fn();
    Object.defineProperty(URL, "createObjectURL", {
      configurable: true,
      value: createObjectURL,
    });
    Object.defineProperty(URL, "revokeObjectURL", {
      configurable: true,
      value: revokeObjectURL,
    });
    Object.defineProperty(HTMLAnchorElement.prototype, "click", {
      configurable: true,
      value: vi.fn(),
    });

    render(<PrivacyCenter records={records} noticeVersion="2026-12-01" />);
    await userEvent.click(
      screen.getByRole("button", { name: "Export my data" }),
    );

    await waitFor(() => expect(createObjectURL).toHaveBeenCalledTimes(1));
    expect(fetch).toHaveBeenCalledWith("/api/v1/privacy/export");
    expect(
      await screen.findByText(/Your data export has been downloaded/),
    ).toBeInTheDocument();
  });

  it("renders the configured Grievance Officer under DPDP Rule 9", () => {
    render(
      <PrivacyCenter
        records={records}
        noticeVersion="2026-12-01"
        grievanceOfficer={{
          name: "Asha Rao",
          email: "grievance@example.in",
        }}
      />,
    );

    expect(
      screen.getByRole("heading", { name: "Grievance Officer" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Asha Rao")).toBeInTheDocument();
    expect(
      screen.getByRole("link", { name: "grievance@example.in" }),
    ).toHaveAttribute("href", "mailto:grievance@example.in");
  });

  it("does not invent grievance contact details when they are unset", () => {
    render(<PrivacyCenter records={records} noticeVersion="2026-12-01" />);

    expect(
      screen.getByText(/Grievance Officer contact details are not configured/),
    ).toBeInTheDocument();
  });

  it("requires a typed confirmation before erasing the account", async () => {
    vi.mocked(fetch).mockResolvedValueOnce(
      okResponse({ deleted_profile: true }),
    );
    supabase.auth.signOut.mockResolvedValue({ error: null });
    const location = mockLocation();

    render(<PrivacyCenter records={records} noticeVersion="2026-12-01" />);

    const erase = screen.getByRole("button", { name: "Erase account" });
    expect(erase).toBeDisabled();

    await userEvent.type(
      screen.getByLabelText("Type ERASE to confirm account deletion"),
      "ERASE",
    );
    expect(erase).toBeEnabled();
    await userEvent.click(erase);

    await waitFor(() => expect(fetch).toHaveBeenCalledTimes(1));
    const call = vi.mocked(fetch).mock.calls[0];
    expect(call?.[0]).toBe("/api/v1/privacy/erase-account");
    expect((call?.[1] as RequestInit).method).toBe("DELETE");
    await waitFor(() => expect(supabase.auth.signOut).toHaveBeenCalled());
    expect(location.assign).toHaveBeenCalledWith("/");
  });
});
