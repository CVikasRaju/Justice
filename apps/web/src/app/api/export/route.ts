import { type NextRequest, NextResponse } from "next/server";
import { z } from "zod";

import { isSameOriginRequest } from "@/lib/api/guards";
import { caseRowSchema, toAnalysisResponse } from "@/lib/api/rows";
import { buildDraftDocument } from "@/lib/export/draft";
import { renderDocx } from "@/lib/export/docx";
import { renderPdf } from "@/lib/export/pdf";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

const requestSchema = z.object({
  caseId: z.string().uuid(),
  format: z.enum(["pdf", "docx"]),
});

function jsonError(detail: string, status: number): NextResponse {
  return NextResponse.json({ detail }, { status });
}

export async function POST(request: NextRequest): Promise<NextResponse> {
  if (
    !isSameOriginRequest(
      request.headers.get("origin"),
      request.headers.get("host"),
    )
  ) {
    return jsonError("Cross-site request rejected", 403);
  }

  const parsed = requestSchema.safeParse(await request.json().catch(() => null));
  if (!parsed.success) {
    return jsonError("A case and a pdf or docx format are required", 400);
  }

  const supabase = await createSupabaseServerClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();
  if (!user) {
    return jsonError("Not authenticated", 401);
  }

  const { data: caseRow } = await supabase
    .from("cases")
    .select(
      "id, title, domain, status, jurisdiction_state, created_at, role_mode, is_case_pack_unlocked",
    )
    .eq("id", parsed.data.caseId)
    .maybeSingle();

  const parsedCase = caseRowSchema.safeParse(caseRow);
  if (!parsedCase.success) {
    return jsonError("The case was not found", 404);
  }

  const { data: analysisRow } = await supabase
    .from("case_analyses")
    .select(
      "structured_output, verified_citations, citation_verification_passed, model_used",
    )
    .eq("case_id", parsed.data.caseId)
    .order("created_at", { ascending: false })
    .limit(1)
    .maybeSingle();

  if (!analysisRow) {
    return jsonError("Analyse this case before exporting a draft", 404);
  }

  let document;
  try {
    document = buildDraftDocument(
      toAnalysisResponse(analysisRow),
      parsedCase.data.title,
    );
  } catch {
    return jsonError("The stored analysis could not be exported", 500);
  }

  const bytes =
    parsed.data.format === "pdf"
      ? await renderPdf(document)
      : await renderDocx(document);

  const filename = `nyayasetu-draft-${parsed.data.caseId.slice(0, 8)}.${parsed.data.format}`;

  return new NextResponse(new Uint8Array(bytes), {
    status: 200,
    headers: {
      "Content-Type":
        parsed.data.format === "pdf"
          ? "application/pdf"
          : "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      "Content-Disposition": `attachment; filename="${filename}"`,
      "Cache-Control": "no-store",
    },
  });
}
