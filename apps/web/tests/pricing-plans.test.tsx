import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";

import { PricingPlans } from "@/components/pricing-plans";

interface CapturedOptions {
  key: string;
  amount?: number;
  order_id?: string;
  subscription_id?: string;
  handler: () => void;
  modal?: { ondismiss?: () => void };
}

let captured: CapturedOptions | null = null;
let opened = 0;

class FakeRazorpay {
  constructor(options: CapturedOptions) {
    captured = options;
  }

  open() {
    opened += 1;
  }
}

function stubCheckout(session: Record<string, unknown>) {
  const fetchMock = vi.fn<
    (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>
  >(async () => new Response(JSON.stringify(session), { status: 200 }));
  vi.stubGlobal("fetch", fetchMock);
  return fetchMock;
}

function useFakeRazorpay() {
  (window as unknown as { Razorpay?: unknown }).Razorpay = FakeRazorpay;
}

afterEach(() => {
  vi.unstubAllGlobals();
  delete (window as unknown as { Razorpay?: unknown }).Razorpay;
  captured = null;
  opened = 0;
});

describe("pricing plans", () => {
  it("shows every INR price and the free daily cap", () => {
    render(<PricingPlans currentTier="free" caseId={null} />);

    expect(
      screen.getByRole("heading", { name: "Citizen Case Pack" }),
    ).toBeInTheDocument();
    expect(
      screen.getByRole("heading", { name: "Advocate Pro" }),
    ).toBeInTheDocument();
    expect(screen.getAllByText("₹199").length).toBeGreaterThan(0);
    expect(screen.getByText("₹699")).toBeInTheDocument();
    expect(screen.getByText(/3 basic queries a day/i)).toBeInTheDocument();
  });

  it("asks for a case before selling the per-case pack", async () => {
    const fetchMock = stubCheckout({});
    const user = userEvent.setup();

    render(<PricingPlans currentTier="free" caseId={null} />);
    await user.click(screen.getByRole("button", { name: /Buy for ₹199/ }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Open the case you want to unlock",
    );
    expect(fetchMock).not.toHaveBeenCalled();
    expect(opened).toBe(0);
  });

  it("opens Razorpay with the server order and never claims an unlock", async () => {
    const fetchMock = stubCheckout({
      key_id: "rzp_test_key",
      order_id: "order_test_0001",
      subscription_id: null,
      amount: 19900,
      currency: "INR",
      plan_code: "citizen_case_pack",
      name: "Citizen Case Pack",
      description: "Unlock OCR analysis and complaint drafting for one case.",
    });
    useFakeRazorpay();
    const user = userEvent.setup();

    render(<PricingPlans currentTier="free" caseId={"case-1"} />);
    await user.click(screen.getByRole("button", { name: /Buy for ₹199/ }));

    await waitFor(() => expect(opened).toBe(1));
    const call = fetchMock.mock.calls[0];
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      plan_code: "citizen_case_pack",
      case_id: "case-1",
    });

    expect(captured).not.toBeNull();
    const options = captured as CapturedOptions;
    expect(options.key).toBe("rzp_test_key");
    expect(options.order_id).toBe("order_test_0001");
    expect(options.amount).toBe(19900);
    expect(options.subscription_id).toBeUndefined();

    expect(screen.queryByText(/access unlocked/i)).not.toBeInTheDocument();

    options.handler();
    expect(await screen.findByRole("status")).toHaveTextContent(
      /signed webhook/i,
    );
    expect(screen.queryByText(/access unlocked/i)).not.toBeInTheDocument();
  });

  it("opens a subscription checkout without an order id", async () => {
    stubCheckout({
      key_id: "rzp_test_key",
      order_id: null,
      subscription_id: "sub_test_advocate",
      amount: 69900,
      currency: "INR",
      plan_code: "advocate_pro",
      name: "Advocate Pro",
      description: "Advocate workspace, drafting and compliance checklists.",
    });
    useFakeRazorpay();
    const user = userEvent.setup();

    render(<PricingPlans currentTier="free" caseId={null} />);
    await user.click(
      screen.getByRole("button", { name: /Subscribe for ₹699/ }),
    );

    await waitFor(() => expect(opened).toBe(1));
    const options = captured as CapturedOptions;
    expect(options.subscription_id).toBe("sub_test_advocate");
    expect(options.order_id).toBeUndefined();
  });

  it("reports a dismissed checkout without charging", async () => {
    stubCheckout({
      key_id: "rzp_test_key",
      order_id: "order_test_0001",
      subscription_id: null,
      amount: 19900,
      currency: "INR",
      plan_code: "citizen_case_pack",
      name: "Citizen Case Pack",
      description: "Unlock OCR analysis and complaint drafting for one case.",
    });
    useFakeRazorpay();
    const user = userEvent.setup();

    render(<PricingPlans currentTier="free" caseId="case-1" />);
    await user.click(screen.getByRole("button", { name: /Buy for ₹199/ }));
    await waitFor(() => expect(opened).toBe(1));

    (captured as CapturedOptions).modal?.ondismiss?.();
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Nothing was charged",
    );
  });

  it("does not offer to buy the plan the user already holds", () => {
    render(<PricingPlans currentTier="advocate_pro" caseId={null} />);

    expect(screen.getByText(/Current plan: Advocate Pro/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Current plan" })).toBeDisabled();
    expect(
      screen.queryByRole("button", { name: /Subscribe for ₹699/ }),
    ).not.toBeInTheDocument();
  });

  it("shows a banner when a case is selected for Case Pack unlock", () => {
    render(<PricingPlans currentTier="free" caseId="case-1" />);

    expect(
      screen.getByText("Selected case ready for Case Pack unlock"),
    ).toBeInTheDocument();
  });

  it("shows the backend error when checkout cannot start", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({ detail: "Payments are not configured" }),
            { status: 503 },
          ),
      ),
    );
    const user = userEvent.setup();

    render(<PricingPlans currentTier="free" caseId={null} />);
    await user.click(
      screen.getAllByRole("button", { name: /Subscribe for ₹199/ })[0],
    );

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Payments are not configured",
    );
    expect(opened).toBe(0);
  });
});
