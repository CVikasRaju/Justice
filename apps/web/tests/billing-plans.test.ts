import { afterEach, describe, expect, it, vi } from "vitest";

import { parseInvoices } from "@/lib/api/rows";
import { createCheckoutSession } from "@/lib/billing/checkout";
import { PRICING_PLANS, formatInr } from "@/lib/billing/plans";

const SESSION = {
  key_id: "rzp_test_key",
  order_id: "order_test_0001",
  subscription_id: null,
  amount: 19900,
  currency: "INR",
  plan_code: "citizen_case_pack",
  name: "Citizen Case Pack",
  description: "Unlock OCR analysis and complaint drafting for one case.",
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("INR plan catalog", () => {
  it("prices every paid plan exactly in INR", () => {
    const expected = new Map([
      ["citizen_case_pack", 19900],
      ["citizen_plus", 19900],
      ["student", 19900],
      ["advocate_pro", 69900],
    ]);

    expect(PRICING_PLANS).toHaveLength(expected.size);
    for (const plan of PRICING_PLANS) {
      expect(plan.amountPaise).toBe(expected.get(plan.code));
      expect(formatInr(plan.amountPaise)).toBe(
        plan.code === "advocate_pro" ? "₹699" : "₹199",
      );
    }
  });

  it("keeps the case pack one-time and the tiers recurring", () => {
    const casePack = PRICING_PLANS.find(
      (plan) => plan.code === "citizen_case_pack",
    );
    expect(casePack?.kind).toBe("order");
    expect(casePack?.tier).toBeNull();

    for (const plan of PRICING_PLANS.filter(
      (item) => item.code !== "citizen_case_pack",
    )) {
      expect(plan.kind).toBe("subscription");
      expect(plan.tier).toBe(plan.code);
    }
  });
});

describe("checkout session request", () => {
  it("posts the plan and case to the same-origin BFF", async () => {
    const fetchMock = vi.fn<
      (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>
    >(async () => new Response(JSON.stringify(SESSION), { status: 200 }));
    vi.stubGlobal("fetch", fetchMock);

    await expect(
      createCheckoutSession("citizen_case_pack", "case-1"),
    ).resolves.toEqual(SESSION);

    const call = fetchMock.mock.calls[0];
    expect(call?.[0]).toBe("/api/v1/billing/checkout");
    expect(call?.[1]?.method).toBe("POST");
    expect(JSON.parse(String(call?.[1]?.body))).toEqual({
      plan_code: "citizen_case_pack",
      case_id: "case-1",
    });
  });

  it("surfaces the backend reason instead of opening checkout", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(JSON.stringify({ detail: "Payments are not configured" }), {
            status: 503,
          }),
      ),
    );

    await expect(createCheckoutSession("citizen_plus")).rejects.toThrow(
      "Payments are not configured",
    );
  });

  it("rejects a malformed session instead of trusting it", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(
        async () =>
          new Response(
            JSON.stringify({ ...SESSION, currency: "USD", amount: 1.5 }),
            { status: 200 },
          ),
      ),
    );

    await expect(createCheckoutSession("citizen_plus")).rejects.toThrow(
      "malformed",
    );
  });
});

describe("invoice row validation", () => {
  const row = {
    id: "9f0c1d2e-3a4b-4c5d-8e9f-0a1b2c3d4e5f",
    plan_code: "advocate_pro",
    description: "Advocate Pro",
    amount_paise: 69900,
    currency: "INR",
    status: "paid",
    paid_at: "2026-12-01T10:00:00+00:00",
  };

  it("parses a retained GST invoice row", () => {
    expect(parseInvoices([row])).toEqual([row]);
    expect(parseInvoices(null)).toEqual([]);
  });

  it("rejects a negative invoice amount", () => {
    expect(() =>
      parseInvoices([{ ...row, amount_paise: -1 }]),
    ).toThrow("Unexpected database row shape");
  });
});
