import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { InvoiceHistory } from "@/components/invoice-history";
import type { BillingInvoice } from "@/lib/api/types";

const invoice: BillingInvoice = {
  id: "9f0c1d2e-3a4b-4c5d-8e9f-0a1b2c3d4e5f",
  plan_code: "advocate_pro",
  description: "Advocate Pro",
  amount_paise: 69900,
  currency: "INR",
  status: "paid",
  paid_at: "2026-12-01T10:00:00+00:00",
};

describe("invoice history", () => {
  it("renders the INR amount and paid status", () => {
    render(<InvoiceHistory invoices={[invoice]} />);

    expect(screen.getByText("₹699")).toBeInTheDocument();
    expect(screen.getByText("Advocate Pro")).toBeInTheDocument();
    expect(screen.getByText("paid")).toBeInTheDocument();
    expect(
      screen.getByText(/anonymized billing facts are retained/i),
    ).toBeInTheDocument();
  });

  it("shows an honest empty state before any payment", () => {
    render(<InvoiceHistory invoices={[]} />);

    expect(
      screen.getByText("No payment has been recorded yet."),
    ).toBeInTheDocument();
    expect(screen.queryByRole("table")).not.toBeInTheDocument();
  });
});
