/**
 * Per-request Content-Security-Policy construction.
 *
 * A fresh nonce is generated for every request in middleware. Next.js reads the
 * nonce from the forwarded request CSP header and stamps its hydration scripts,
 * so production never needs `'unsafe-inline'` or `'unsafe-eval'` for scripts.
 */

export const RAZORPAY_CHECKOUT_ORIGIN = "https://checkout.razorpay.com";
export const RAZORPAY_API_ORIGIN = "https://api.razorpay.com";
export const RAZORPAY_TELEMETRY_ORIGIN = "https://lumberjack.razorpay.com";

export interface CspOptions {
  nonce: string;
  supabaseUrl: string;
  production: boolean;
}

export function createNonce(): string {
  return Buffer.from(crypto.randomUUID()).toString("base64");
}

function supabaseOrigins(supabaseUrl: string): {
  origin: string;
  websocket: string;
} {
  const url = new URL(supabaseUrl);
  return {
    origin: url.origin,
    websocket: `${url.protocol === "https:" ? "wss:" : "ws:"}//${url.host}`,
  };
}

export function buildContentSecurityPolicy(options: CspOptions): string {
  const supabase = supabaseOrigins(options.supabaseUrl);
  const scriptSrc = [
    "'self'",
    `'nonce-${options.nonce}'`,
    "'strict-dynamic'",
    RAZORPAY_CHECKOUT_ORIGIN,
    ...(options.production ? [] : ["'unsafe-eval'"]),
  ].join(" ");

  return [
    "default-src 'self'",
    "base-uri 'self'",
    "object-src 'none'",
    "frame-ancestors 'none'",
    "form-action 'self'",
    `script-src ${scriptSrc}`,
    "style-src 'self' 'unsafe-inline'",
    `img-src 'self' data: blob: ${supabase.origin} https://*.razorpay.com`,
    "font-src 'self' data:",
    `connect-src 'self' ${supabase.origin} ${supabase.websocket} ` +
      `${RAZORPAY_API_ORIGIN} ${RAZORPAY_TELEMETRY_ORIGIN}`,
    `frame-src 'self' ${RAZORPAY_API_ORIGIN} ${RAZORPAY_CHECKOUT_ORIGIN}`,
    "upgrade-insecure-requests",
  ].join("; ");
}

/** Headers that never vary per request and stay in next.config.ts. */
export const STATIC_SECURITY_HEADERS = [
  {
    key: "Strict-Transport-Security",
    value: "max-age=63072000; includeSubDomains; preload",
  },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  {
    key: "Permissions-Policy",
    value: "camera=(self), microphone=(self), geolocation=(), payment=()",
  },
] as const;

export function buildSecurityHeaders(options: CspOptions) {
  return [
    {
      key: "Content-Security-Policy",
      value: buildContentSecurityPolicy(options),
    },
    ...STATIC_SECURITY_HEADERS,
  ];
}
