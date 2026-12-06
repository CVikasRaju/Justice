export type RoleMode = "citizen" | "advocate" | "police_io";

export type CaseDomain =
  | "CRIMINAL"
  | "CONSTITUTIONAL"
  | "CYBER"
  | "CONSUMER"
  | "PROPERTY";

export interface Citation {
  act_code: string;
  section_number: string;
  quote_snippet: string | null;
}

export interface ChargeBreakdown {
  offence: string;
  section: string;
  nature: string;
  punishment: string;
}

export interface ComplianceItem {
  requirement: string;
  authority: string;
  status: string;
  note: string;
}

export interface CitizenOutput {
  role_mode: "citizen";
  plain_language_summary: string;
  rights: string[];
  charge_breakdown: ChargeBreakdown[];
  immediate_steps: string[];
  draft: string | null;
  citations: Citation[];
  needs_clarification: boolean;
  clarification_questions: string[];
}

export interface AdvocateOutput {
  role_mode: "advocate";
  issue_summary: string;
  applicable_law: string[];
  legal_ingredients: string[];
  supporting_arguments: string[];
  opposing_arguments: string[];
  procedural_lapses: string[];
  draft: string | null;
  citations: Citation[];
  needs_clarification: boolean;
  clarification_questions: string[];
}

export interface PoliceOutput {
  role_mode: "police_io";
  incident_summary: string;
  recommended_sections: string[];
  compliance_checklist: ComplianceItem[];
  charge_sheet_gaps: string[];
  draft: string | null;
  citations: Citation[];
  needs_clarification: boolean;
  clarification_questions: string[];
}

export type StructuredOutput = CitizenOutput | AdvocateOutput | PoliceOutput;

export interface VerifiedCitation {
  act_code: string;
  section_number: string;
  heading: string;
  canonical_text: string;
  status: string;
  quote_snippet: string | null;
  cited_subsection: string | null;
}

export interface AnalysisResponse {
  state: "CLARIFY" | "ANALYZE";
  clarification_questions: string[];
  output: StructuredOutput | null;
  verified_citations: VerifiedCitation[];
  citation_verification_passed: boolean;
  unverified_citations_removed: number;
  requires_regeneration: boolean;
  disclaimer: string;
  model_used: string;
}

export type CaseFacts = Record<string, string | boolean | number>;

export interface CaseSummary {
  id: string;
  title: string;
  domain: string;
  jurisdiction_state: string | null;
  status: string;
  role_mode: string;
  is_case_pack_unlocked: boolean;
  created_at: string;
}

export interface CaseDocumentSummary {
  id: string;
  case_id: string;
  mime_type: string;
  file_size_bytes: number;
  ocr_status: string;
  redacted_text: string | null;
  download_url: string | null;
}

export interface ConsentRecord {
  purpose_code: string;
  consented: boolean;
  consented_at: string;
  withdrawn_at: string | null;
  notice_version: string;
}

export interface BillingInvoice {
  id: string;
  plan_code: string;
  description: string;
  amount_paise: number;
  currency: string;
  status: string;
  paid_at: string;
}

export interface ErasureResponse {
  deleted_profile: boolean;
  deleted_cases: number;
  deleted_documents: number;
  deleted_analyses: number;
  deleted_files: number;
  audit_event_recorded: boolean;
}

export interface CrosswalkRow {
  old_act_code: string;
  old_section: string;
  new_act_code: string;
  new_section: string;
  change_summary: string;
  punishment_delta: string | null;
  procedural_delta: string | null;
}

export interface DirectoryProfile {
  full_name: string;
  bar_council_state: string;
  enrolment_number: string;
  enrolment_year: number;
  qualifications: string;
  practice_areas: string[];
  courts_practised: string[];
  languages_spoken: string[];
  office_city: string;
  office_state: string;
  contact_email: string;
  contact_phone: string | null;
}

export interface ComplianceSource {
  section_number: string;
  heading: string;
  content: string;
}

export interface ApiErrorBody {
  detail?: string;
}
