import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { ComplianceChecklist } from "@/components/compliance-checklist";

const items = [
  {
    section_number: "35",
    heading: "Notice of appearance before police officer",
    content: "The police officer shall give notice of the grounds of arrest.",
  },
  {
    section_number: "105",
    heading: "Audio-video recording of search and seizure",
    content: "The search shall be recorded by audio-video means.",
  },
  {
    section_number: "173",
    heading: "Information in cognizable cases",
    content: "Every information relating to a cognizable offence shall be recorded.",
  },
  {
    section_number: "176",
    heading: "Forensic evidence",
    content: "Forensic evidence is mandatory for offences punishable by seven years or more.",
  },
];

describe("BNSS compliance checklist", () => {
  beforeEach(() => {
    window.localStorage.clear();
  });

  it("renders every stored bare-Act requirement", () => {
    render(<ComplianceChecklist items={items} />);

    expect(
      screen.getByText(/BNSS Section 105 — Audio-video recording/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/The search shall be recorded by audio-video means/),
    ).toBeInTheDocument();
    expect(screen.getByText("0 of 4 complete")).toBeInTheDocument();
  });

  it("tracks progress and persists it on this device", async () => {
    const { unmount } = render(<ComplianceChecklist items={items} />);

    await userEvent.click(
      screen.getByRole("checkbox", { name: /BNSS Section 105/ }),
    );

    expect(screen.getByText("1 of 4 complete")).toBeInTheDocument();
    expect(screen.getByRole("progressbar")).toHaveAttribute(
      "aria-valuenow",
      "25",
    );
    expect(
      JSON.parse(
        window.localStorage.getItem("nyayasetu.bnss.checklist") ?? "{}",
      ),
    ).toEqual({ "105": true });

    unmount();
    render(<ComplianceChecklist items={items} />);
    await waitFor(() =>
      expect(
        screen.getByRole("checkbox", { name: /BNSS Section 105/ }),
      ).toBeChecked(),
    );
  });
});
