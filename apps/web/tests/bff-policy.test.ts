import { describe, expect, it } from "vitest";

import {
  homePathForRole,
  isSameOriginRequest,
  isSafePathSegment,
  resolveApiPath,
  safeNextPath,
} from "@/lib/api/guards";

describe("BFF path allowlist", () => {
  it("maps an allowed prefix to the versioned engine path", () => {
    expect(
      resolveApiPath(["cases", "8d3c7f26-1c1c-4b1f-9b1a-1c9a4c7e1f22"]),
    ).toBe("/api/v1/cases/8d3c7f26-1c1c-4b1f-9b1a-1c9a4c7e1f22");
    expect(resolveApiPath(["privacy", "erase-account"])).toBe(
      "/api/v1/privacy/erase-account",
    );
    expect(resolveApiPath(["billing", "checkout"])).toBe(
      "/api/v1/billing/checkout",
    );
  });

  it("rejects unknown prefixes and traversal", () => {
    expect(resolveApiPath([])).toBeNull();
    expect(resolveApiPath(["admin"])).toBeNull();
    expect(resolveApiPath(["cases", ".."])).toBeNull();
    expect(resolveApiPath(["cases", "%2e%2e"])).toBeNull();
    expect(resolveApiPath(["cases", "a/b"])).toBeNull();
    expect(resolveApiPath(["cases", "a\\b"])).toBeNull();
  });

  it("only accepts bounded path segments", () => {
    expect(isSafePathSegment("cases")).toBe(true);
    expect(isSafePathSegment(".")).toBe(false);
    expect(isSafePathSegment("..")).toBe(false);
    expect(isSafePathSegment("x".repeat(129))).toBe(false);
    expect(isSafePathSegment("")).toBe(false);
  });
});

describe("same-origin mutation guard", () => {
  it("accepts an origin that matches the host", () => {
    expect(
      isSameOriginRequest("https://app.nyayasetu.test", "app.nyayasetu.test"),
    ).toBe(true);
  });

  it("rejects a missing or cross-site origin", () => {
    expect(isSameOriginRequest(null, "app.nyayasetu.test")).toBe(false);
    expect(isSameOriginRequest("https://evil.test", "app.nyayasetu.test")).toBe(
      false,
    );
    expect(isSameOriginRequest("not a url", "app.nyayasetu.test")).toBe(false);
  });
});

describe("post-login redirect guard", () => {
  it("accepts a same-origin absolute path", () => {
    expect(safeNextPath("/citizen")).toBe("/citizen");
    expect(safeNextPath("/citizen/cases/abc")).toBe("/citizen/cases/abc");
  });

  it("rejects protocol-relative and external targets", () => {
    expect(safeNextPath("//evil.test")).toBeNull();
    expect(safeNextPath("https://evil.test")).toBeNull();
    expect(safeNextPath("citizen")).toBeNull();
    expect(safeNextPath(null)).toBeNull();
  });

  it("maps roles to a single home workspace", () => {
    expect(homePathForRole("citizen")).toBe("/citizen");
    expect(homePathForRole("advocate")).toBe("/advocate");
    expect(homePathForRole("student")).toBe("/advocate");
    expect(homePathForRole("police_io")).toBe("/police");
    expect(homePathForRole("police_admin")).toBe("/police");
    expect(homePathForRole("unknown")).toBe("/citizen");
  });
});
