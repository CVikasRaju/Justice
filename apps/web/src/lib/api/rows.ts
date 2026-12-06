import { z } from "zod";

import { LEGAL_DISCLAIMER } from "@/lib/legal/disclaimer";
import type {
  AnalysisResponse,
  BillingInvoice,
  CaseSummary,
  ConsentRecord,
  CrosswalkRow,
  DirectoryProfile,
} from "@/lib/api/types";

export const caseFactValueSchema = z.union([
  z.string(),
  z.boolean(),
  z.number(),
]);

export const profileRowSchema = z.object({
  role: z.string(),
  full_name: z.string(),
  is_adult_confirmed: z.boolean(),
  state_jurisdiction: z.string().nullable(),
});

export const caseRowSchema = z.object({
  id: z.string(),
  title: z.string(),
  domain: z.string(),
  status: z.string(),
  jurisdiction_state: z.string().nullable(),
  created_at: z.string(),
  role_mode: z.string().default("citizen"),
  is_case_pack_unlocked: z.boolean().default(false),
  intake_facts: z
    .record(caseFactValueSchema)
    .optional()
    .transform((value) => value ?? {}),
});

export const citationSchema = z.object({
  act_code: z.string(),
  section_number: z.string(),
  quote_snippet: z.string().nullable().default(null),
});

export const verifiedCitationSchema = citationSchema.extend({
  heading: z.string(),
  canonical_text: z.string(),
  status: z.string(),
  cited_subsection: z.string().nullable().default(null),
});

const citizenOutputSchema = z.object({
  role_mode: z.literal("citizen"),
  plain_language_summary: z.string(),
  rights: z.array(z.string()).default([]),
  charge_breakdown: z
    .array(
      z.object({
        offence: z.string(),
        section: z.string(),
        nature: z.string(),
        punishment: z.string(),
      }),
    )
    .default([]),
  immediate_steps: z.array(z.string()).default([]),
  draft: z.string().nullable().default(null),
  citations: z.array(citationSchema).default([]),
  needs_clarification: z.boolean().default(false),
  clarification_questions: z.array(z.string()).default([]),
});

const advocateOutputSchema = z.object({
  role_mode: z.literal("advocate"),
  issue_summary: z.string(),
  applicable_law: z.array(z.string()).default([]),
  legal_ingredients: z.array(z.string()).default([]),
  supporting_arguments: z.array(z.string()).default([]),
  opposing_arguments: z.array(z.string()).default([]),
  procedural_lapses: z.array(z.string()).default([]),
  draft: z.string().nullable().default(null),
  citations: z.array(citationSchema).default([]),
  needs_clarification: z.boolean().default(false),
  clarification_questions: z.array(z.string()).default([]),
});

const policeOutputSchema = z.object({
  role_mode: z.literal("police_io"),
  incident_summary: z.string(),
  recommended_sections: z.array(z.string()).default([]),
  compliance_checklist: z
    .array(
      z.object({
        requirement: z.string(),
        authority: z.string(),
        status: z.string(),
        note: z.string(),
      }),
    )
    .default([]),
  charge_sheet_gaps: z.array(z.string()).default([]),
  draft: z.string().nullable().default(null),
  citations: z.array(citationSchema).default([]),
  needs_clarification: z.boolean().default(false),
  clarification_questions: z.array(z.string()).default([]),
});

export const structuredOutputSchema = z.discriminatedUnion("role_mode", [
  citizenOutputSchema,
  advocateOutputSchema,
  policeOutputSchema,
]);

export const analysisRowSchema = z.object({
  structured_output: z.unknown(),
  verified_citations: z.array(verifiedCitationSchema).default([]),
  citation_verification_passed: z.boolean(),
  model_used: z.string(),
});

export const consentRowSchema = z.object({
  purpose_code: z.string(),
  consented: z.boolean(),
  consented_at: z.string(),
  withdrawn_at: z.string().nullable(),
  notice_version: z.string(),
});

export const billingInvoiceRowSchema = z.object({
  id: z.string(),
  plan_code: z.string(),
  description: z.string(),
  amount_paise: z.number().int().nonnegative(),
  currency: z.string(),
  status: z.string(),
  paid_at: z.string(),
});

export const crosswalkRowSchema = z.object({
  old_act_code: z.string(),
  old_section: z.string(),
  new_act_code: z.string(),
  new_section: z.string(),
  change_summary: z.string(),
  punishment_delta: z.string().nullable(),
  procedural_delta: z.string().nullable(),
});

export const directoryRowSchema = z.object({
  full_name: z.string(),
  bar_council_state: z.string(),
  enrolment_number: z.string(),
  enrolment_year: z.number(),
  qualifications: z.string(),
  practice_areas: z.array(z.string()),
  courts_practised: z.array(z.string()),
  languages_spoken: z.array(z.string()),
  office_city: z.string(),
  office_state: z.string(),
  contact_email: z.string(),
  contact_phone: z.string().nullable(),
});

export const statuteChunkSchema = z.object({
  section_number: z.string(),
  heading: z.string(),
  content: z.string(),
});

function parseArray<S extends z.ZodTypeAny>(
  schema: S,
  data: unknown,
): z.output<S>[] {
  const parsed = z.array(schema).safeParse(data ?? []);
  if (!parsed.success) {
    throw new Error("Unexpected database row shape");
  }
  return parsed.data;
}

export function parseProfiles(data: unknown) {
  return parseArray(profileRowSchema, data);
}

export function parseCases(data: unknown): CaseSummary[] {
  return parseArray(caseRowSchema, data).map((row) => ({
    id: row.id,
    title: row.title,
    domain: row.domain,
    status: row.status,
    jurisdiction_state: row.jurisdiction_state,
    created_at: row.created_at,
    role_mode: row.role_mode,
    is_case_pack_unlocked: row.is_case_pack_unlocked,
  }));
}

export function parseConsents(data: unknown): ConsentRecord[] {
  return parseArray(consentRowSchema, data);
}

export function parseCrosswalk(data: unknown): CrosswalkRow[] {
  return parseArray(crosswalkRowSchema, data);
}

export function parseInvoices(data: unknown): BillingInvoice[] {
  return parseArray(billingInvoiceRowSchema, data);
}

export function parseDirectory(data: unknown): DirectoryProfile[] {
  return parseArray(directoryRowSchema, data);
}

export function parseStatuteChunks(data: unknown) {
  return parseArray(statuteChunkSchema, data);
}

export function toAnalysisResponse(data: unknown): AnalysisResponse {
  const parsed = analysisRowSchema.safeParse(data);
  if (!parsed.success) {
    throw new Error("Unexpected stored analysis shape");
  }

  const output = structuredOutputSchema.safeParse(parsed.data.structured_output);
  if (!output.success) {
    throw new Error("Unexpected stored structured output shape");
  }

  return {
    state: "ANALYZE",
    clarification_questions: [],
    output: output.data,
    verified_citations: parsed.data.verified_citations,
    citation_verification_passed: parsed.data.citation_verification_passed,
    unverified_citations_removed: 0,
    requires_regeneration: false,
    disclaimer: LEGAL_DISCLAIMER,
    model_used: parsed.data.model_used,
  };
}
