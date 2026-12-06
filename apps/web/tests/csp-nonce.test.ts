import { describe, expect, it } from "vitest";

import {
  STATIC_SECURITY_HEADERS,
  buildContentSecurityPolicy,
  buildSecurityHeaders,
  createNonce,
} from "@/lib/security/csp";

const SUPABASE_URL = "https://abcdefgh.supabase.co";

function directive(csp: string, name: string): string {
  return (
    csp
      .split(";")
      .map((part) => part.trim())
      .find((part) => part.startsWith(`${name} `)) ?? ""
  );
}

describe("per-request CSP nonces", () => {
  it("emits a distinct nonce and policy for two consecutive requests", () => {
    const firstNonce = createNonce();
    const secondNonce = createNonce();

    expect(firstNonce).not.toBe(secondNonce);

    const first = buildContentSecurityPolicy({
      nonce: firstNonce,
      supabaseUrl: SUPABASE_URL,
      production: true,
    });
    const second = buildContentSecurityPolicy({
      nonce: secondNonce,
      supabaseUrl: SUPABASE_URL,
      production: true,
    });

    expect(first).not.toBe(second);
    expect(first).toContain(`'nonce-${firstNonce}'`);
    expect(second).toContain(`'nonce-${secondNonce}'`);
  });

  it("never permits inline or eval scripts in production", () => {
    const csp = buildContentSecurityPolicy({
      nonce: createNonce(),
      supabaseUrl: SUPABASE_URL,
      production: true,
    });
    const scriptSrc = directive(csp, "script-src");

    expect(scriptSrc).toContain("'nonce-");
    expect(scriptSrc).toContain("'strict-dynamic'");
    expect(scriptSrc).toContain("https://checkout.razorpay.com");
    expect(scriptSrc).not.toContain("'unsafe-inline'");
    expect(scriptSrc).not.toContain("'unsafe-eval'");
    expect(csp).not.toMatch(/script-src[^;]*unsafe-inline/);
    expect(csp).not.toMatch(/script-src[^;]*unsafe-eval/);
  });

  it("allows eval only for local development tooling", () => {
    const dev = buildContentSecurityPolicy({
      nonce: createNonce(),
      supabaseUrl: SUPABASE_URL,
      production: false,
    });

    expect(directive(dev, "script-src")).toContain("'unsafe-eval'");
    expect(directive(dev, "script-src")).not.toContain("'unsafe-inline'");
  });

  it("scopes connect-src to self, the configured Supabase host and Razorpay", () => {
    const csp = buildContentSecurityPolicy({
      nonce: createNonce(),
      supabaseUrl: SUPABASE_URL,
      production: true,
    });
    const connectSrc = directive(csp, "connect-src");

    expect(connectSrc).toContain("'self'");
    expect(connectSrc).toContain("https://abcdefgh.supabase.co");
    expect(connectSrc).toContain("wss://abcdefgh.supabase.co");
    expect(connectSrc).toContain("https://api.razorpay.com");
    expect(connectSrc).not.toContain("*.supabase.co");
  });

  it("scopes frames to the Razorpay checkout", () => {
    const csp = buildContentSecurityPolicy({
      nonce: createNonce(),
      supabaseUrl: SUPABASE_URL,
      production: true,
    });
    const frameSrc = directive(csp, "frame-src");

    expect(frameSrc).toContain("'self'");
    expect(frameSrc).toContain("https://api.razorpay.com");
    expect(frameSrc).toContain("https://checkout.razorpay.com");
    expect(frameSrc).not.toContain("'unsafe-inline'");
  });

  it("keeps HSTS and the other hardened headers intact", () => {
    const headers = new Map(
      buildSecurityHeaders({
        nonce: createNonce(),
        supabaseUrl: SUPABASE_URL,
        production: true,
      }).map((header) => [header.key, header.value]),
    );

    expect(headers.get("Strict-Transport-Security")).toBe(
      "max-age=63072000; includeSubDomains; preload",
    );
    expect(headers.get("X-Frame-Options")).toBe("DENY");
    expect(headers.get("X-Content-Type-Options")).toBe("nosniff");
    expect(headers.get("Referrer-Policy")).toBe(
      "strict-origin-when-cross-origin",
    );
    expect(headers.get("Permissions-Policy")).toBe(
      "camera=(self), microphone=(self), geolocation=(), payment=()",
    );
    expect(headers.get("Content-Security-Policy")).toContain(
      "default-src 'self'",
    );
    expect(STATIC_SECURITY_HEADERS).toHaveLength(5);
  });
});
