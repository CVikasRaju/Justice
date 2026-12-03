# NyayaSetu AI — Legal Intelligence & Case-Strategy Platform Blueprint

> **Working Title:** NyayaSetu AI *(easily rebrandable)*
> **Scope:** Indian Constitution, BNS, BNSS, BSA, IT Act, Consumer Protection Act, NI Act (Sec 138), and modular State Property Laws
> **Target Roles:** Citizens (B2C), Advocates / Lawyers & Law Students (B2B), Police / Investigating Officers (B2G)

---

## What Is Inside This Blueprint Package?

This package is designed for **specification-first AI-assisted development ("vibe engineering")**. Drop all files in this archive into a `/docs` folder (and copy `AGENT.md` to your repository root) before launching your AI coding agent (Antigravity, Cursor, Claude Code, or OpenCode).

| File | Purpose |
| :--- | :--- |
| `PRD.md` | Complete Product Requirements Document: user roles, features, modular law packs, Razorpay monetization, and Bar Council of India (BCI) Rule 36 legal guardrails. |
| `ARCHITECTURE.md` | Full-stack architecture (Next.js + Python FastAPI + Supabase `pgvector`/FTS), Zero-Hallucination Hybrid RAG pipeline, complete PostgreSQL + RLS SQL schema, and monorepo layout. |
| `SECURITY_AND_PRIVACY.md` | Defense-in-depth security architecture, India DPDP Act 2023 / DPDP Rules 2025 compliance controls, PII redaction before LLM calls, OWASP Web/LLM hardening, and file-upload isolation. |
| `IMPLEMENTATION_PLAN.md` | Step-by-step build phases (Phase 0 to Phase 5) with concrete tasks and strict Definition of Done (DoD) gates. |
| `VERIFICATION_AND_AUDIT.md` | Mandatory 6-layer automated cross-verification protocol (static checks, security & secrets, RLS penetration tests, zero-hallucination legal accuracy suite, DPDP erasure checks, BCI UI audit). |
| `AGENT.md` | Persistent behavioral contract and engineering rules for your AI coding agent (use as `CLAUDE.md`, `.cursorrules`, or system rules). |
| `MASTER_PROMPT.md` | Ready-to-copy prompts: (1) Initial Kickoff Prompt, (2) Phase Continuation Prompt, and (3) Final Cross-Verification & Security Audit Prompt. |

---

## Recommended Workflow

1. Create a new Git repository and add these files under `docs/` (place `AGENT.md` at the repo root).
2. Create `.env.example` first and verify `.gitignore` blocks all `.env*` files before writing any application code.
3. Open your AI coding agent and paste **Prompt 1 (Initial Kickoff)** from `MASTER_PROMPT.md`.
4. Do **not** let the agent skip phases. After each phase, require the agent to run the corresponding checks in `VERIFICATION_AND_AUDIT.md` and show actual command outputs before proceeding.
5. After Phase 5, run **Prompt 3 (Full Cross-Verification & Adversarial Security Audit)** from `MASTER_PROMPT.md`.
