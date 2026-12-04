import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { CitationDrawer } from "@/components/citation-drawer";

const citation = {
  act_code: "BNSS_2023",
  section_number: "105",
  heading: "Audio-video recording of search and seizure",
  canonical_text:
    "The searching officer shall cause the search to be recorded by audio-video means.",
  status: "ACTIVE",
  quote_snippet: "recorded by audio-video means",
  cited_subsection: null,
};

describe("verified citation drawer", () => {
  it("shows the official bare-Act text for a verified citation", () => {
    render(<CitationDrawer citations={[citation]} unverifiedRemoved={0} />);

    expect(screen.getByText("BNSS_2023 · Section 105")).toBeInTheDocument();
    expect(
      screen.getByText(
        /The searching officer shall cause the search to be recorded/,
      ),
    ).toBeInTheDocument();
    expect(screen.getByText("In force")).toBeInTheDocument();
  });

  it("reports removed unverified references", () => {
    render(<CitationDrawer citations={[]} unverifiedRemoved={2} />);

    expect(
      screen.getByText(/No citation could be verified for this answer/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/2 unverified references removed before display/),
    ).toBeInTheDocument();
  });
});
