import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";

import { getPublicEnv } from "@/lib/env";

const PROTECTED_PREFIXES = [
  "/citizen",
  "/advocate",
  "/police",
  "/privacy",
  "/onboarding",
];

const AUTH_PREFIXES = ["/auth/sign-in", "/auth/sign-up"];

function matches(path: string, prefix: string): boolean {
  return path === prefix || path.startsWith(`${prefix}/`);
}

export async function middleware(request: NextRequest): Promise<NextResponse> {
  let response = NextResponse.next({ request });
  const env = getPublicEnv();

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
          response = NextResponse.next({ request });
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

  const path = request.nextUrl.pathname;
  const isProtected = PROTECTED_PREFIXES.some((prefix) => matches(path, prefix));
  const isAuthPage = AUTH_PREFIXES.some((prefix) => matches(path, prefix));

  if (!user && isProtected) {
    const signIn = request.nextUrl.clone();
    signIn.pathname = "/auth/sign-in";
    signIn.search = "";
    signIn.searchParams.set("next", path);
    return NextResponse.redirect(signIn);
  }

  if (user && isAuthPage) {
    const onboarding = request.nextUrl.clone();
    onboarding.pathname = "/onboarding";
    onboarding.search = "";
    return NextResponse.redirect(onboarding);
  }

  return response;
}

export const config = {
  matcher: [
    "/citizen/:path*",
    "/advocate/:path*",
    "/police/:path*",
    "/privacy/:path*",
    "/onboarding/:path*",
    "/auth/:path*",
    "/api/:path*",
  ],
};
