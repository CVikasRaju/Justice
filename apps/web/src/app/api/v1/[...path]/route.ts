import type { NextRequest } from "next/server";

import { forwardToEngine } from "@/lib/server/engine-proxy";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

type Context = { params: Promise<{ path: string[] | undefined }> };

export async function GET(
  request: NextRequest,
  context: Context,
): Promise<Response> {
  return forwardToEngine(request, context);
}

export async function POST(
  request: NextRequest,
  context: Context,
): Promise<Response> {
  return forwardToEngine(request, context);
}

export async function PATCH(
  request: NextRequest,
  context: Context,
): Promise<Response> {
  return forwardToEngine(request, context);
}

export async function DELETE(
  request: NextRequest,
  context: Context,
): Promise<Response> {
  return forwardToEngine(request, context);
}
