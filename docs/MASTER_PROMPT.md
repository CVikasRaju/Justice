# Master Prompts for Your AI Coding Agent

Copy and paste these prompts into **Antigravity, Cursor, Claude Code, or OpenCode** after placing the blueprint files in your repository (`AGENT.md` in root, all other `.md` files inside `docs/`).

---

## Prompt 1: Initial Project Kickoff (Paste First)

```text
Act as a Principal Full-Stack Engineer, AI Systems Architect, and Application Security Specialist.

We are building **NyayaSetu AI**, a production-grade, secure, Indian Legal Intelligence and Case-Strategy platform serving three user roles on a unified verified legal knowledge base:
1. Citizens (plain-language Constitutional rights, FIR/Notice OCR decoder, opponent mistake finder, complaint drafter, neutral Advocate Directory)
2. Advocates & Law Students (IPC<->BNS / CrPC<->BNSS mapper, case strategy & counter-arguments, procedural lapse detector, court-ready pleading drafter)
3. Police / Investigating Officers (incident-to-BNS recommender, mandatory BNSS/BSA compliance checklists, charge-sheet validator)

Before writing a single line of code, read ALL blueprint files in this repository thoroughly:
- `AGENT.md`
- `docs/PRD.md`
- `docs/ARCHITECTURE.md`
- `docs/SECURITY_AND_PRIVACY.md`
- `docs/IMPLEMENTATION_PLAN.md`
- `docs/VERIFICATION_AND_AUDIT.md`

### Strict Execution Rules:
1. Follow `docs/IMPLEMENTATION_PLAN.md` strictly phase by phase. Start ONLY with **Phase 0**.
2. Enforce every security, DPDP Act 2023 / Rules 2025 privacy, PII redaction, RLS, Razorpay HMAC, and Bar Council of India (BCI) Rule 36 compliance rule in `docs/SECURITY_AND_PRIVACY.md` and `docs/PRD.md`.
3. Never hardcode secrets, never expose `SUPABASE_SERVICE_ROLE_KEY` to frontend code, and never leave `TODO` stubs or fake mocked core logic.
4. At the end of Phase 0, execute all applicable checks from `docs/VERIFICATION_AND_AUDIT.md`, fix any errors autonomously until 100% green, and output a brief Phase 0 Verification Summary with exact command results. Then wait for my confirmation before starting Phase 1.

Begin now by confirming you have read all 6 blueprint files, summarizing the Phase 0 file plan, and executing Phase 0.
```

---

## Prompt 2: Phase Continuation Prompt (Paste After Each Phase Passes)

```text
Phase [X] looks good. Now proceed to **Phase [X+1]** of `docs/IMPLEMENTATION_PLAN.md`.

Remember:
- Adhere strictly to `AGENT.md`, `docs/ARCHITECTURE.md`, and `docs/SECURITY_AND_PRIVACY.md`.
- Write real, automated tests for every new backend pipeline, security boundary, and UI flow built in this phase.
- Run ALL relevant verification gates in `docs/VERIFICATION_AND_AUDIT.md` (`tsc --noEmit`, `eslint`, `ruff`, `mypy`, `pytest`, `next build`, and security/citation/RLS checks).
- If any test or build fails, diagnose and fix the root cause autonomously without weakening security rules or skipping tests.
- Report exact terminal verification results when complete and stop for my review before the next phase.
```

---

## Prompt 3: Final Cross-Verification & Adversarial Security Audit Prompt (Paste After Phase 5)

```text
Stop building new features. Switch roles to an **Adversarial Security Auditor, LegalTech QA Lead, and Code Reviewer**.

Execute a complete, end-to-end audit of the entire codebase against every single requirement in `docs/VERIFICATION_AND_AUDIT.md` (Layers 1 through 6):
1. **Layer 1 (Build & Types):** Run `tsc --noEmit`, `npm run lint`, `npm run build`, `ruff check`, `mypy`, and `pytest -v`.
2. **Layer 2 (Security & Secrets):** Scan the entire repo for hardcoded keys/secrets, verify `.gitignore`, confirm `SUPABASE_SERVICE_ROLE_KEY` is never referenced in frontend code, verify 100% of PostgreSQL tables have RLS enabled with strict policies, and verify HTTP security headers.
3. **Layer 3 (Penetration Tests):** Run and verify automated tests for Cross-Tenant IDOR isolation, Free-tier paywall bypass attempts, Razorpay invalid HMAC webhook spoofing, malicious magic-byte file uploads, and PDF prompt injection payloads.
4. **Layer 4 (Zero-Hallucination Legal Suite):** Run the Golden Legal Test Suite confirming IPC<->BNS mapping (IPC 420 -> BNS 318), Article 22 arrest rights, BNSS Sec 105 search videography, BNSS Sec 173 Zero FIR, and 100% rejection of fabricated citations by `CitationVerifier`.
5. **Layer 5 (DPDP Privacy Audit):** Verify zero raw PII (Aadhaar, PAN, phone, email) leaks into LLM payloads, verify unbundled consent enforcement, and verify 1-click cascading account erasure deletes user cases/docs/profile while preserving anonymized audit logs.
6. **Layer 6 (BCI Rule 36 & UI Audit):** Verify zero ratings, reviews, testimonials, or paid boosts exist in the Advocate Directory, verify the non-solicitation entry modal works, and verify persistent legal disclaimers render on all AI screens.

For every single defect, vulnerability, or warning discovered: fix the root cause immediately and re-run the suite until 100% pass. Finally, generate `VERIFICATION_REPORT.md` in the root directory with pass/fail status and exact command outputs for all 6 layers.
```
