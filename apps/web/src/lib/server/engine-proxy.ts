import "server-only";

import { type NextRequest, NextResponse } from "next/server";

import { isSameOriginRequest, resolveApiPath } from "@/lib/api/guards";
import { getServerEnv } from "@/lib/env";
import { createSupabaseServerClient } from "@/lib/supabase/server";

const MUTATING_METHODS = new Set(["POST", "PATCH", "DELETE"]);

function jsonError(detail: string, status: number): NextResponse {
  return NextResponse.json({ detail }, { status });
}

/**
 * Forwards a browser request to the FastAPI legal engine.
 *
 * The Supabase access token is read from the httpOnly session cookie and added
 * here, so the token never reaches client JavaScript and the engine still
 * verifies identity from the JWT alone.
 */
export async function forwardToEngine(
  request: NextRequest,
  context: { params: Promise<{ path: string[] | undefined }> },
): Promise<NextResponse> {
  const { path } = await context.params;
  const upstreamPath = resolveApiPath(path ?? []);
  if (!upstreamPath) {
    return jsonError("Not found", 404);
  }

  if (
    MUTATING_METHODS.has(request.method) &&
    !isSameOriginRequest(
      request.headers.get("origin"),
      request.headers.get("host"),
    )
  ) {
    return jsonError("Cross-site request rejected", 403);
  }

  const supabase = await createSupabaseServerClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    return jsonError("Not authenticated", 401);
  }

  const {
    data: { session },
  } = await supabase.auth.getSession();
  const token = session?.access_token;
  if (!token) {
    return jsonError("Not authenticated", 401);
  }

  const headers: Record<string, string> = {
    Authorization: `Bearer ${token}`,
  };
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers["Content-Type"] = contentType;
  }

  const body = MUTATING_METHODS.has(request.method)
    ? await request.arrayBuffer()
    : undefined;

  const upstreamUrl = `${getServerEnv().AI_ENGINE_BASE_URL}${upstreamPath}${request.nextUrl.search}`;

  let upstream: Response;
  try {
    upstream = await fetch(upstreamUrl, {
      method: request.method,
      headers,
      body: body && body.byteLength > 0 ? body : undefined,
      cache: "no-store",
    });
  } catch {
    return jsonError("The legal engine is unreachable", 502);
  }

  if (upstream.status === 204) {
    return new NextResponse(null, { status: 204 });
  }

  const responseHeaders = new Headers();
  const upstreamContentType = upstream.headers.get("content-type");
  if (upstreamContentType) {
    responseHeaders.set("Content-Type", upstreamContentType);
  }
  responseHeaders.set("Cache-Control", "no-store");

  return new NextResponse(await upstream.arrayBuffer(), {
    status: upstream.status,
    headers: responseHeaders,
  });
}
