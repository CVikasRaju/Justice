import { z } from "zod";

import type { PaidPlanCode } from "@/lib/billing/plans";

export const checkoutSessionSchema = z.object({
  key_id: z.string().min(1),
  order_id: z.string().nullable(),
  subscription_id: z.string().nullable(),
  amount: z.number().int().nonnegative(),
  currency: z.literal("INR"),
  plan_code: z.string(),
  name: z.string(),
  description: z.string(),
});

export type CheckoutSession = z.infer<typeof checkoutSessionSchema>;

async function readError(response: Response): Promise<string> {
  const body = (await response.json().catch(() => ({}))) as {
    detail?: unknown;
  };
  return typeof body.detail === "string"
    ? body.detail
    : "Checkout could not be started";
}

/**
 * Asks the backend to create the Razorpay order or subscription.
 *
 * The returned session is only a checkout instruction: it never unlocks a plan,
 * and the browser never receives a secret. Entitlements change only when the
 * backend verifies Razorpay's signed webhook.
 */
export async function createCheckoutSession(
  planCode: PaidPlanCode,
  caseId?: string | null,
): Promise<CheckoutSession> {
  const response = await fetch("/api/v1/billing/checkout", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      plan_code: planCode,
      case_id: caseId ?? null,
    }),
  });

  if (!response.ok) {
    throw new Error(await readError(response));
  }

  const parsed = checkoutSessionSchema.safeParse(await response.json());
  if (!parsed.success) {
    throw new Error("The checkout session was malformed");
  }
  return parsed.data;
}

const RAZORPAY_CHECKOUT_SCRIPT =
  "https://checkout.razorpay.com/v1/checkout.js";

export interface RazorpayCheckoutOptions {
  key: string;
  currency: string;
  name: string;
  description: string;
  amount?: number;
  order_id?: string;
  subscription_id?: string;
  handler: () => void;
  modal?: { ondismiss?: () => void };
  theme?: { color: string };
}

export interface RazorpayInstance {
  open: () => void;
}

export type RazorpayConstructor = new (
  options: RazorpayCheckoutOptions,
) => RazorpayInstance;

declare global {
  interface Window {
    Razorpay?: RazorpayConstructor;
  }
}

export function loadRazorpayCheckout(timeoutMs = 15000): Promise<void> {
  if (typeof window === "undefined") {
    return Promise.reject(
      new Error("Checkout is only available in the browser"),
    );
  }
  if (window.Razorpay) {
    return Promise.resolve();
  }

  // The root layout preloads Checkout.js with the request nonce, so this is a
  // bounded wait rather than a second script injection. The fallback keeps the
  // client working in environments where the layout script is unavailable.
  const selector = `script[src="${RAZORPAY_CHECKOUT_SCRIPT}"]`;
  if (!document.querySelector<HTMLScriptElement>(selector)) {
    const script = document.createElement("script");
    script.src = RAZORPAY_CHECKOUT_SCRIPT;
    script.async = true;
    document.body.appendChild(script);
  }

  return new Promise((resolve, reject) => {
    const started = Date.now();
    const timer = window.setInterval(() => {
      if (window.Razorpay) {
        window.clearInterval(timer);
        resolve();
        return;
      }
      if (Date.now() - started > timeoutMs) {
        window.clearInterval(timer);
        reject(new Error("The Razorpay checkout could not be loaded"));
      }
    }, 50);
  });
}

export function openRazorpayCheckout(
  session: CheckoutSession,
  handlers: { onConfirmed: () => void; onDismiss: () => void },
): RazorpayInstance {
  const Razorpay = window.Razorpay;
  if (!Razorpay) {
    throw new Error("The Razorpay checkout is not available");
  }

  const options: RazorpayCheckoutOptions = {
    key: session.key_id,
    currency: session.currency,
    name: "NyayaSetu AI",
    description: session.description,
    handler: handlers.onConfirmed,
    modal: { ondismiss: handlers.onDismiss },
    theme: { color: "#0f172a" },
  };
  if (session.order_id) {
    options.order_id = session.order_id;
    options.amount = session.amount;
  }
  if (session.subscription_id) {
    options.subscription_id = session.subscription_id;
  }

  const instance = new Razorpay(options);
  instance.open();
  return instance;
}
