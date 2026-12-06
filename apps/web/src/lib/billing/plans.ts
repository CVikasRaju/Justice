export type PaidPlanCode =
  | "citizen_case_pack"
  | "citizen_plus"
  | "student"
  | "advocate_pro";

export interface PricingPlan {
  code: PaidPlanCode;
  name: string;
  kind: "order" | "subscription";
  tier: string | null;
  amountPaise: number;
  cadence: string;
  audience: string;
  description: string;
  includes: readonly string[];
}

export const FREE_PLAN = {
  name: "Free",
  audience: "Start here",
  amountPaise: 0,
  cadence: "forever",
  description: "3 basic AI queries a day with verified citations.",
  includes: [
    "Plain-language case explainer",
    "Verified Articles and Sections",
    "DPDP privacy controls",
  ],
} as const;

export const PRICING_PLANS: readonly PricingPlan[] = [
  {
    code: "citizen_case_pack",
    name: "Citizen Case Pack",
    kind: "order",
    tier: null,
    amountPaise: 19900,
    cadence: "one-time, per case",
    audience: "Citizens preparing one complaint",
    description:
      "Unlock OCR analysis and complaint drafting for a single case.",
    includes: [
      "OCR of one FIR, notice or charge sheet",
      "Complaint drafting with verified citations",
      "No recurring charge",
    ],
  },
  {
    code: "citizen_plus",
    name: "Citizen Plus",
    kind: "subscription",
    tier: "citizen_plus",
    amountPaise: 19900,
    cadence: "per month",
    audience: "Citizens with ongoing matters",
    description:
      "Unlimited basic queries, OCR and complaint drafting across your cases.",
    includes: [
      "Unlimited basic AI queries (fair use)",
      "OCR and document analysis",
      "Complaint drafting for every case",
    ],
  },
  {
    code: "student",
    name: "Student",
    kind: "subscription",
    tier: "student",
    amountPaise: 19900,
    cadence: "per month",
    audience: "Verified law students",
    description: "The advocate workspace and drafting tools at a student rate.",
    includes: [
      "Advocate workspace access",
      "Drafting and compliance checklists",
      "Verified student status required",
    ],
  },
  {
    code: "advocate_pro",
    name: "Advocate Pro",
    kind: "subscription",
    tier: "advocate_pro",
    amountPaise: 69900,
    cadence: "per month",
    audience: "Practising advocates",
    description:
      "Full advocate workspace with issue analysis and compliance tools.",
    includes: [
      "Issue analysis with verified citations",
      "Drafting and procedural checklists",
      "Arrest, search and BNSS compliance checks",
    ],
  },
];

export function formatInr(amountPaise: number): string {
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(amountPaise / 100);
}

