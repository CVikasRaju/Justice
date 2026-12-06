"use client";

import { useState } from "react";

import {
  createCheckoutSession,
  loadRazorpayCheckout,
  openRazorpayCheckout,
} from "@/lib/billing/checkout";
import {
  FREE_PLAN,
  PRICING_PLANS,
  formatInr,
  type PricingPlan,
} from "@/lib/billing/plans";

const TIER_LABELS: Record<string, string> = {
  free: "Free",
  citizen_plus: "Citizen Plus",
  student: "Student",
  advocate_pro: "Advocate Pro",
  police_station: "Police Institutional",
};

interface PricingPlansProps {
  currentTier: string;
  caseId: string | null;
}

export function PricingPlans({ currentTier, caseId }: PricingPlansProps) {
  const [busy, setBusy] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  function isCurrent(plan: PricingPlan): boolean {
    return plan.tier !== null && plan.tier === currentTier;
  }

  async function start(plan: PricingPlan) {
    if (busy) {
      return;
    }
    setBusy(plan.code);
    setError(null);
    setMessage(null);

    try {
      if (plan.kind === "order" && !caseId) {
        throw new Error(
          "Open the case you want to unlock, then use its Case Pack link.",
        );
      }

      const session = await createCheckoutSession(plan.code, caseId);
      await loadRazorpayCheckout();
      openRazorpayCheckout(session, {
        onConfirmed: () => {
          setBusy(null);
          setMessage(
            "Razorpay accepted the payment. Access activates only after our server verifies the signed webhook, so refresh in a few seconds.",
          );
        },
        onDismiss: () => {
          setBusy(null);
          setMessage("Checkout closed without a payment. Nothing was charged.");
        },
      });
    } catch (checkoutError) {
      setBusy(null);
      setError(
        checkoutError instanceof Error
          ? checkoutError.message
          : "Checkout could not be started",
      );
    }
  }

  return (
    <section aria-labelledby="plans-heading" className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2
            id="plans-heading"
            className="text-lg font-semibold text-slate-900"
          >
            Transparent INR plans
          </h2>
          <p className="mt-1 text-sm text-slate-600">
            Prices include GST. Pay by UPI, card or net banking through
            Razorpay. No auto-charge without an active subscription.
          </p>
        </div>
        <div className="text-left sm:text-right">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Current plan: {TIER_LABELS[currentTier] ?? currentTier}
          </p>
          {caseId ? (
            <p className="mt-1 text-xs text-emerald-800">
              Selected case ready for Case Pack unlock
            </p>
          ) : null}
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <article className="flex flex-col rounded-2xl border border-slate-200 bg-white p-5">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            {FREE_PLAN.audience ?? "Start here"}
          </p>
          <h3 className="mt-1 text-lg font-semibold text-slate-900">
            {FREE_PLAN.name}
          </h3>
          <p className="mt-2 text-2xl font-semibold text-slate-900">
            {formatInr(FREE_PLAN.amountPaise)}
          </p>
          <p className="text-xs text-slate-500">{FREE_PLAN.cadence}</p>
          <p className="mt-3 text-sm text-slate-600">
            {FREE_PLAN.description}
          </p>
          <ul className="mt-3 space-y-1 text-sm text-slate-700">
            {FREE_PLAN.includes.map((item) => (
              <li key={item}>• {item}</li>
            ))}
          </ul>
          <p className="mt-auto pt-4 text-xs font-semibold text-slate-500">
            3 basic queries a day
          </p>
        </article>

        {PRICING_PLANS.map((plan) => {
          const current = isCurrent(plan);
          return (
            <article
              key={plan.code}
              className="flex flex-col rounded-2xl border border-slate-200 bg-white p-5"
            >
              <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                {plan.audience}
              </p>
              <h3 className="mt-1 text-lg font-semibold text-slate-900">
                {plan.name}
              </h3>
              <p className="mt-2 text-2xl font-semibold text-slate-900">
                {formatInr(plan.amountPaise)}
              </p>
              <p className="text-xs text-slate-500">{plan.cadence}</p>
              <p className="mt-3 text-sm text-slate-600">
                {plan.description}
              </p>
              <ul className="mt-3 space-y-1 text-sm text-slate-700">
                {plan.includes.map((item) => (
                  <li key={item}>• {item}</li>
                ))}
              </ul>

              <button
                type="button"
                disabled={current || busy !== null}
                onClick={() => void start(plan)}
                className="mt-auto w-full rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-700 disabled:opacity-60"
              >
                {current
                  ? "Current plan"
                  : busy === plan.code
                    ? "Opening checkout…"
                    : plan.kind === "order"
                      ? `Buy for ${formatInr(plan.amountPaise)}`
                      : `Subscribe for ${formatInr(plan.amountPaise)}/mo`}
              </button>
            </article>
          );
        })}
      </div>

      <p className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-xs text-amber-900">
        Access is enabled only by Razorpay&apos;s signed webhook on our server.
        Closing the browser at the payment step never grants a plan.
      </p>

      {message ? (
        <p
          role="status"
          className="rounded-lg border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900"
        >
          {message}
        </p>
      ) : null}
      {error ? (
        <p
          role="alert"
          className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800"
        >
          {error}
        </p>
      ) : null}
    </section>
  );
}
