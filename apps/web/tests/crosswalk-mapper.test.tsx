import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";

import { CrosswalkMapper } from "@/components/crosswalk-mapper";
import type { CrosswalkRow } from "@/lib/api/types";

const rows: CrosswalkRow[] = [
  {
    old_act_code: "IPC_1860",
    old_section: "420",
    new_act_code: "BNS_2023",
    new_section: "318",
    change_summary: "Cheating is consolidated into BNS Section 318.",
    punishment_delta: "Maximum imprisonment increased to seven years.",
    procedural_delta: null,
  },
  {
    old_act_code: "IPC_1860",
    old_section: "302",
    new_act_code: "BNS_2023",
    new_section: "103",
    change_summary: "Murder remains punishable with death or imprisonment.",
    punishment_delta: null,
    procedural_delta: null,
  },
];

describe("statutory crosswalk mapper", () => {
  it("maps a repealed IPC section to its active BNS equivalent", async () => {
    render(<CrosswalkMapper rows={rows} />);

    expect(screen.getByText(/2 mappings shown/)).toBeInTheDocument();

    await userEvent.type(screen.getByLabelText("Section or article"), "420");

    expect(
      screen.getByText("IPC 1860 420 → BNS 2023 318"),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Cheating is consolidated into BNS Section 318/),
    ).toBeInTheDocument();
    expect(
      screen.getByText(/Maximum imprisonment increased to seven years/),
    ).toBeInTheDocument();
    expect(screen.queryByText(/IPC 1860 302/)).not.toBeInTheDocument();
  });

  it("can search from the active code side", async () => {
    render(<CrosswalkMapper rows={rows} />);

    await userEvent.selectOptions(
      screen.getByLabelText("Search by"),
      "new",
    );
    await userEvent.type(screen.getByLabelText("Section or article"), "103");

    expect(
      screen.getByText("IPC 1860 302 → BNS 2023 103"),
    ).toBeInTheDocument();
    expect(screen.queryByText(/BNS 2023 318/)).not.toBeInTheDocument();
  });
});
