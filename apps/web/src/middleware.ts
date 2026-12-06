import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

import { getPublicEnv } from "@/lib/env";
import {
  buildContentSecurityPolicy,
  createNonce,
} from "@/lib/security/csp";

const PROTECTED_PREFIXES = [
  "/citizen",
  "/advocate",
  "/police",
  "/pricing",
  "/privacy",
  "/onboarding",
];

const AUTH_PREFIXES = ["/auth/sign-in", "/auth/sign-up"];

function matches(path: string, prefix: string): boolean {
  return path === prefix || path.startsWith(`${prefix}/`);
}

function withCsp(response: NextResponse, csp: string): NextResponse {
  response.headers.set("Content-Security-Policy", csp);
  return response;
}

export async function middleware(request: NextRequest): Promise<NextResponse> {
  const env = getPublicEnv();
  const nonce = createNonce();
  const csp = buildContentSecurityPolicy({
    nonce,
    supabaseUrl: env.NEXT_PUBLIC_SUPABASE_URL,
    production: process.env.NODE_ENV === "production",
  });

  // Next.js reads the nonce from this request header and stamps its own
  // hydration scripts, so no inline-script exemption is required.
  const requestHeaders = new Headers(request.headers);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", csp);

  let response = NextResponse.next({ request: { headers: requestHeaders } });

  const path = request.nextUrl.pathname;
  const isProtected = PROTECTED_PREFIXES.some((prefix) => matches(path, prefix));
  const isAuthPage = AUTH_PREFIXES.some((prefix) => matches(path, prefix));
  const needsSession = isProtected || isAuthPage || path.startsWith("/api");

  // Public pages still receive the nonce policy, but they never depend on the
  // auth service being reachable.
  if (!needsSession) {
    return withCsp(response, csp);
  }

  const supabase = createServerClient(
    env.NEXT_PUBLIC_SUPABASE_URL,
    env.NEXT_PUBLIC_SUPABASE_ANON_KEY,
    {
      cookies: {
        getAll() {
          return request.cookies.getAll();
        },
        setAll(cookiesToSet) {
          cookiesToSet.forEach(({ name, value }) => {
            request.cookies.set(name, value);
          });
          response = NextResponse.next({
            request: { headers: requestHeaders },
          });
          cookiesToSet.forEach(({ name, value, options }) => {
            response.cookies.set(name, value, options);
          });
        },
      },
    },
  );

  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user && isProtected) {
    const signIn = request.nextUrl.clone();
    signIn.pathname = "/auth/sign-in";
    signIn.search = "";
    signIn.searchParams.set("next", path);
    return withCsp(NextResponse.redirect(signIn), csp);
  }

  if (user && isAuthPage) {
    const onboarding = request.nextUrl.clone();
    onboarding.pathname = "/onboarding";
    onboarding.search = "";
    return withCsp(NextResponse.redirect(onboarding), csp);
  }

  return withCsp(response, csp);
}

export const config = {
  matcher: [
    {
      source:
        "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico|css|js|map|txt|xml)$).*)",
      missing: [
        { type: "header", key: "next-router-prefetch" },
        { type: "header", key: "purpose", value: "prefetch" },
      ],
    },
  ],
};
