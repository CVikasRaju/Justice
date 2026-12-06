import type {
  AnalysisResponse,
  CaseFacts,
  RoleMode,
} from "@/lib/api/types";

export interface AnalyzeInput {
  query: string;
  facts: CaseFacts;
  caseId?: string | null;
  domain?: string | null;
  clarificationAnswers?: Record<string, string>;
  draftRequested?: boolean;
  endpoint?: string;
}

async function readError(response: Response): Promise<string> {
  const body = (await response.json().catch(() => ({}))) as {
    detail?: unknown;
  };
  return typeof body.detail === "string"
    ? body.detail
    : "The legal engine rejected the request";
}

export async function postJson<T>(
  path: string,
  body: unknown,
): Promise<T> {
  const response = await fetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  if (!response.ok) {
    throw new Error(await readError(response));
  }

  return (await response.json()) as T;
}

export async function analyzeCase(
  input: AnalyzeInput,
): Promise<AnalysisResponse> {
  const endpoint = input.endpoint ?? "/api/v1/analysis/analyze";
  return postJson<AnalysisResponse>(endpoint, {
    query: input.query,
    facts: input.facts,
    domain: input.domain ?? null,
    case_id: input.caseId ?? null,
    clarification_answers: input.clarificationAnswers ?? {},
  });
}

export async function generateDraft(
  input: AnalyzeInput,
): Promise<AnalysisResponse> {
  return postJson<AnalysisResponse>("/api/v1/drafts/generate", {
    query: input.query,
    facts: input.facts,
    case_id: input.caseId ?? null,
    clarification_answers: input.clarificationAnswers ?? {},
  });
}

export const MAX_UPLOAD_BYTES = 10 * 1024 * 1024;
export const ALLOWED_UPLOAD_TYPES = [
  "application/pdf",
  "image/jpeg",
  "image/png",
];

/**
 * Mirrors the backend guard so a 10 MB or wrong-type upload is rejected
 * before the request leaves the browser.
 */
export function validateUpload(file: {
  size: number;
  type: string;
}): string | null {
  if (!ALLOWED_UPLOAD_TYPES.includes(file.type)) {
    return "Only PDF, JPEG and PNG documents can be uploaded.";
  }
  if (file.size > MAX_UPLOAD_BYTES) {
    return "The document is larger than the 10 MB limit.";
  }
  if (file.size === 0) {
    return "The document is empty.";
  }
  return null;
}

export async function analyzeDocument(
  file: File,
  options: {
    caseId?: string | null;
    query: string;
    facts?: CaseFacts;
  },
): Promise<AnalysisResponse> {
  const form = new FormData();
  form.append("file", file);
  form.append("query", options.query);
  form.append("facts", JSON.stringify(options.facts ?? {}));
  if (options.caseId) {
    form.append("case_id", options.caseId);
  }

  const response = await fetch("/api/v1/ocr/analyze", {
    method: "POST",
    body: form,
  });

  if (!response.ok) {
    throw new Error(await readError(response));
  }

  return (await response.json()) as AnalysisResponse;
}

export function roleModeForRole(role: string): RoleMode {
  if (role === "police_io" || role === "police_admin") {
    return "police_io";
  }
  if (role === "advocate" || role === "student") {
    return "advocate";
  }
  return "citizen";
}
