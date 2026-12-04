import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it } from "vitest";

import { DirectoryBrowser } from "@/components/directory-browser";
import type { DirectoryProfile } from "@/lib/api/types";

const advocates: DirectoryProfile[] = [
  {
    full_name: "Asha Rao",
    bar_council_state: "Karnataka",
    enrolment_number: "KAR/1234/2015",
    enrolment_year: 2015,
    qualifications: "B.A. LL.B., LL.M.",
    practice_areas: ["Criminal", "Constitutional"],
    courts_practised: ["High Court of Karnataka", "District Court, Bengaluru"],
    languages_spoken: ["English", "Kannada"],
    office_city: "Bengaluru",
    office_state: "Karnataka",
    contact_email: "asha@example.com",
    contact_phone: "+91 9000000000",
  },
  {
    full_name: "Rahul Mehta",
    bar_council_state: "Maharashtra",
    enrolment_number: "MAH/9876/2011",
    enrolment_year: 2011,
    qualifications: "B.L.S. LL.B.",
    practice_areas: ["Consumer"],
    courts_practised: ["District Court, Pune"],
    languages_spoken: ["English", "Marathi"],
    office_city: "Pune",
    office_state: "Maharashtra",
    contact_email: "rahul@example.com",
    contact_phone: null,
  },
];

describe("BCI Rule 36 advocate directory", () => {
  beforeEach(() => {
    window.sessionStorage.clear();
  });

  it("blocks the listing until the self-initiated lookup is acknowledged", async () => {
    render(<DirectoryBrowser advocates={advocates} />);

    expect(
      screen.getByRole("heading", { name: "A self-initiated advocate lookup" }),
    ).toBeInTheDocument();
    expect(screen.queryByText("Asha Rao")).not.toBeInTheDocument();

    const enter = screen.getByRole("button", { name: "Enter the directory" });
    expect(enter).toBeDisabled();

    await userEvent.click(
      screen.getByRole("checkbox", {
        name: /I am looking up an advocate of my own accord/,
      }),
    );
    expect(enter).toBeEnabled();
    await userEvent.click(enter);

    expect(screen.getByText("Asha Rao")).toBeInTheDocument();
    expect(screen.getByText(/KAR\/1234\/2015/)).toBeInTheDocument();
  });

  it("shows only objective filters and never promotional controls", async () => {
    window.sessionStorage.setItem(
      "nyayasetu.directory.acknowledged.v1",
      "true",
    );
    render(<DirectoryBrowser advocates={advocates} />);

    expect(
      screen.getByRole("heading", { name: "Objective filters only" }),
    ).toBeInTheDocument();
    expect(screen.queryByText(/Hire Now/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/Call Now/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Featured$/)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Sponsored$/)).not.toBeInTheDocument();
    expect(screen.queryByText(/Top Lawyer/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/★★★★★/)).not.toBeInTheDocument();

    await userEvent.selectOptions(
      screen.getByLabelText("State"),
      "Maharashtra",
    );
    expect(screen.getByText("Rahul Mehta")).toBeInTheDocument();
    expect(screen.queryByText("Asha Rao")).not.toBeInTheDocument();
  });
});
