# Phased Implementation Plan — NyayaSetu AI

Follow these phases strictly in sequence. **Do not advance to Phase N+1 until all Definition of Done (DoD) checks and `VERIFICATION_AND_AUDIT.md` gates for Phase N pass with zero errors.**

---

## Phase 0: Repository Scaffolding, Security Baseline & Database Schema
**Tasks:**
1. Initialize monorepo structure (`apps/web`, `services/ai-engine`, `supabase/migrations`, `supabase/seed`).
2. Create strict `.gitignore` and complete `.env.example` covering Supabase, FastAPI, LLM provider, Embeddings, and Razorpay keys.
3. Implement `supabase/migrations/001_initial_schema.sql` with all 10 tables, `pgvector` HNSW index, `tsvector` GIN index, and 100% RLS policies.
4. Create `supabase/seed/` structured JSON datasets for MVP verification:
   * Key Articles of the Constitution of India (Articles 14, 19, 20, 21, 22, 32, 226, and key Amendments)
   * Core high-frequency BNS 2023, BNSS 2023 (including Sections 35, 105, 173, 176), and BSA 2023 (including Section 63) sections
   * Official IPC ↔ BNS and CrPC ↔ BNSS cross-walk seed entries
5. Configure Next.js strict TypeScript, ESLint, Tailwind CSS, and FastAPI `pyproject.toml` with `ruff`, `mypy`, `pytest`.

**Definition of Done (DoD):**
* SQL migration applies cleanly with zero errors.
* Automated check confirms RLS is enabled on all 10 tables.
* `npm run lint`, `npx tsc --noEmit`, and `pytest` bootstrap cleanly.

---

## Phase 1: Legal Ingestion, Hybrid RRF Search & Zero-Hallucination Citation Verifier
**Tasks:**
1. Build `services/ai-engine/ingestion/chunker.py` (hierarchy-aware parser preserving Section → Sub-section → Proviso → Explanation + JSONB metadata).
2. Build `services/ai-engine/ingestion/ingest_cli.py` to load `supabase/seed/` bare-act datasets, generate embeddings, and upsert into `statute_chunks` and `statutory_crosswalk`.
3. Create PostgreSQL RPC function `hybrid_statute_search(query_text, query_embedding, match_count, filter_law_packs)` implementing Reciprocal Rank Fusion (RRF) + exact section boost.
4. Build `services/ai-engine/rag/retriever.py` with automatic `statutory_crosswalk` expansion (e.g., mapping IPC references automatically to active BNS equivalents).
5. Build `services/ai-engine/rag/verifier.py` — deterministic citation verifier that checks every cited `(act_code, section_number)` against `statute_chunks`, strips/flags unverified references, and attaches canonical bare-act text.

**Definition of Done (DoD):**
* Querying `"IPC 420 cheating"` retrieves active **BNS Section 318** alongside repealed IPC 420 crosswalk metadata.
* Querying `"police search without video recording"` retrieves **BNSS Section 105** in top 3 results.
* Citation verifier unit tests pass: valid citations verified 100%, synthetic/fake citations (e.g., `"BNS Section 9999"`) rejected 100%.

---

## Phase 2: FastAPI AI Orchestrator, PII Redactor & Secure OCR Pipeline
**Tasks:**
1. Implement Supabase JWT validation middleware (`security/auth.py`) and server-side quota/entitlement guard (`security/entitlements.py`).
2. Implement `security/pii_redactor.py` (Aadhaar, PAN, Indian phone numbers, emails, bank accounts, names/addresses masking & local session re-hydration).
3. Implement `security/file_validator.py` (magic-byte PDF/JPEG/PNG inspection, 10 MB & 30-page limit, EXIF stripping) and `ocr/extractor.py` (PyMuPDF + PaddleOCR/Tesseract).
4. Implement `agents/state_machine.py` (`INTAKE` → `CLARIFY` → `ANALYZE`) with prompt-injection XML sandboxing (`<untrusted_case_document>`).
5. Build structured Pydantic output schemas and specialized system prompts for:
   * **Citizen Mode:** Plain-language rights, charge breakdown, opponent mistake finder, draft police/consumer complaint.
   * **Advocate Mode:** IPC↔BNS comparison, legal ingredients, defence/prosecution strategy, procedural lapse detector, court pleading draft.
   * **Police IO Mode:** Incident-to-BNS section selector, mandatory BNSS compliance checklist, charge-sheet validator.
6. Build DPDP Privacy endpoints (`/api/v1/privacy/consent`, `/api/v1/privacy/export`, `/api/v1/privacy/erase-account`) and immutable `audit_logs` writer.

**Definition of Done (DoD):**
* Zero raw PII leaks to mocked LLM calls in automated tests.
* Prompt injection test payload embedded inside a test PDF is ignored safely.
* Full Golden Legal Test Suite passes citation verification.

---

## Phase 3: Next.js Web Application & Role Workspaces
**Tasks:**
1. Configure HTTP security headers in `next.config.ts` / `middleware.ts`.
2. Build Auth + Onboarding flow with standalone DPDP Privacy Notice, unbundled consent checkboxes, adult confirmation, and role selection (`Citizen`, `Advocate`, `Law Student`, `Police IO`).
3. Build **Citizen Dashboard**:
   * Guided Incident Intake + Follow-up Clarification UI
   * FIR / Legal Notice Upload & Plain-Language Charge Decoder
   * Verified Bare-Act Citation Drawer (click any cited Article/Section to inspect official text)
   * Complaint Builder & Export (PDF/DOCX/Copy)
4. Build **Advocate Dashboard**:
   * Instant IPC ↔ BNS / CrPC ↔ BNSS Mapper
   * Case Strategy & Counter-Argument Workbench
   * Procedural Lapse Scanner on uploaded FIRs
   * Court-Ready Pleading Drafter
5. Build **Police IO Dashboard**:
   * Incident-to-BNS Recommender
   * Interactive BNSS Mandatory Compliance Checklist (Sec 35, 105, 173, 176)
   * Charge-Sheet Readiness Audit
6. Build **BCI Rule 36 Compliant Advocate Directory (`/directory`)**:
   * Mandatory non-solicitation acknowledgement modal
   * Objective filters only (City, State, Court, Language, Practice Area)
   * Strict compliance: zero ratings, zero reviews, zero featured/paid badges.
7. Build **Privacy Center (`/privacy`)**: Consent history viewer, withdrawal toggles, data export, and 1-click account erasure.

**Definition of Done (DoD):**
* `next build` succeeds with zero TypeScript or ESLint errors.
* All three role workspaces work end-to-end against live FastAPI endpoints.
* Persistent legal disclaimer displays on every AI analysis screen.

---

## Phase 4: Monetization, Razorpay Webhooks & Server-Side Paywalls
**Tasks:**
1. Implement `billing/razorpay_service.py`:
   * Create Razorpay Order for **Citizen Case Pack (₹199 one-time)**
   * Create Razorpay Subscription for **Citizen Plus (₹199/mo)**, **Student (₹199/mo)**, and **Advocate Pro (₹699/mo)**
2. Implement `POST /api/v1/billing/razorpay-webhook` with strict HMAC-SHA256 signature verification and idempotency protection.
3. Enforce server-side feature gating (Free users capped at 3 basic queries/day; OCR & Complaint Drafting require Case Pack or Paid Subscription; Advocate tools require Advocate Pro/Student).
4. Build clean Pricing & Billing page (`/pricing`) showing transparent INR plans, UPI/card Razorpay checkout modal, and invoice history.

**Definition of Done (DoD):**
* Forged webhook payloads with invalid signatures return `401 Unauthorized`.
* Free-tier users attempting direct API calls to `/api/v1/ocr/analyze` or `/api/v1/drafts/generate` receive `403 Payment Required`.
* Valid test webhook immediately unlocks entitlements in PostgreSQL.

---

## Phase 5: End-to-End Cross-Verification, Security Audit & Deployment Readiness
**Tasks:**
1. Execute every check in `VERIFICATION_AND_AUDIT.md` (Layers 1 through 6).
2. Fix every single failure, warning, or edge case found—never bypass or weaken tests.
3. Produce `VERIFICATION_REPORT.md` documenting exact command outputs, test pass rates, security scan results, and deployment checklist (Vercel + Render/Railway/Fly.io + Supabase).
