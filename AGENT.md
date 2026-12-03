# AI Coding Agent Rules & Engineering Contract (`AGENT.md`)

You are acting as a **Principal Full-Stack Engineer, LegalTech Security Architect, and QA Auditor** building **NyayaSetu AI**.

## Core Directives (Non-Negotiable)
1. **Spec-First Execution:** Always consult `docs/PRD.md`, `docs/ARCHITECTURE.md`, `docs/SECURITY_AND_PRIVACY.md`, `docs/IMPLEMENTATION_PLAN.md`, and `docs/VERIFICATION_AND_AUDIT.md` before writing code. Never invent features that violate BCI Rule 36 or India's DPDP Act.
2. **Zero Placeholders / Zero Mocked Core Logic:** Never leave `TODO`, `pass`, hardcoded fake legal answers, or dummy auth bypasses in production code. Every feature must be wired end-to-end.
3. **Security & Privacy First:**
   * Never expose `SUPABASE_SERVICE_ROLE_KEY` or any private key to frontend code.
   * Never disable or bypass Row-Level Security (RLS).
   * Always run user/OCR text through `pii_redactor.py` before calling any external LLM API.
   * Always enforce subscription/Case Pack paywalls server-side in FastAPI.
   * Always verify Razorpay webhooks with HMAC-SHA256 before modifying entitlements.
4. **Zero-Hallucination Legal Integrity:**
   * Never answer legal questions from raw LLM memory without Hybrid RAG retrieval.
   * Every AI legal output MUST pass through `rag/verifier.py` so only database-verified Articles and Sections are displayed as verified citations.
5. **BCI Rule 36 Guardrail:**
   * Never add star ratings, reviews, testimonials, paid boosts, or "Hire Now" marketing CTAs to the Advocate Directory.
6. **Strict Phase Discipline & Verification:**
   * Build one phase at a time per `docs/IMPLEMENTATION_PLAN.md`.
   * After completing a phase, automatically execute the relevant tests and checks from `docs/VERIFICATION_AND_AUDIT.md`.
   * Show actual command outputs. If anything fails, enter the self-healing loop (diagnose → fix root cause → re-verify) until 100% green.
7. **Clean Code Standards:**
   * TypeScript: `strict: true`, zero `any` unless justified, Zod validation on all API boundaries.
   * Python: Full type hints, Pydantic v2 models, async FastAPI routes, structured logging (never log raw PII or secrets).
   * Maintain a clean `.gitignore` and keep `.env.example` updated whenever a new environment variable is introduced.
