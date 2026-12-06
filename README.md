<div align="center">

# NyayaSetu AI

**Grounded Indian legal intelligence — verified citations, DPDP-grade privacy, and focused workspaces for citizens, advocates, and police.**

[![Next.js](https://img.shields.io/badge/Next.js-15-000000?logo=nextdotjs&logoColor=white)](https://nextjs.org)
[![React](https://img.shields.io/badge/React-19-087EA4?logo=react&logoColor=white)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-strict-3178C6?logo=typescript&logoColor=white)](https://www.typescriptlang.org)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.115+-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com)
[![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)](https://www.python.org)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%2B%20pgvector-4169E1?logo=postgresql&logoColor=white)](https://github.com/pgvector/pgvector)

[![Backend tests](https://img.shields.io/badge/backend%20tests-126%20passed-success)](#verification-and-quality-gates)
[![Web tests](https://img.shields.io/badge/web%20tests-65%20passed-success)](#verification-and-quality-gates)
[![RLS](https://img.shields.io/badge/RLS-12%2F12%20tables-success)](#security-and-compliance)
[![CSP](https://img.shields.io/badge/CSP-per--request%20nonce-success)](#security-and-compliance)

[Architecture](docs/ARCHITECTURE.md) · [Security model](docs/SECURITY_AND_PRIVACY.md) · [Product spec](docs/PRD.md) · [Verification report](VERIFICATION_REPORT.md) · [Breach runbook](docs/BREACH_RUNBOOK.md)

</div>

> **Legal information, not legal advice.** NyayaSetu AI is not a law firm and does not practise law. Every output is legal information and drafting assistance that must be reviewed by a qualified advocate before filing or reliance. See the [legal disclaimer](#legal-disclaimer).

---

## Why NyayaSetu AI

Most legal chatbots answer from model memory. NyayaSetu is built around a different contract: **the model explains, the database verifies.**

| Principle | How it is enforced |
| :--- | :--- |
| **Retrieval, not recall** | Hybrid statutory search combines PostgreSQL full-text search with `pgvector` HNSW, fused using Reciprocal Rank Fusion. Exact `Section`/`Article` matches get a boost, and the IPC/BNS/CrPC/BNSS crosswalk surfaces the active provision when a repealed code is cited. |
| **Deterministic citations** | Every citation returned by the model is checked against `statute_chunks`. Unverified citations are stripped from verified badges and flagged; canonical bare-Act text is attached to the response. |
| **Privacy before inference** | Aadhaar, PAN, phone, email, bank and address identifiers are replaced with session tokens before any external LLM call. Only redacted text leaves the engine; placeholders are rehydrated in memory for the owner. |
| **Compliance by construction** | Versioned DPDP consent ledger, purpose-scoped checks, cascading erasure, one-year audit logs, server-side RBAC/paywalls, HMAC-verified Razorpay webhooks, and a BCI Rule 36 neutral advocate directory. |
| **One backend, three roles** | Citizen, advocate/student and police workspaces share the same FastAPI engine and verified corpus, so a section cannot mean different things in different screens. |

---

## Table of contents

- [Why NyayaSetu AI](#why-nyayasetu-ai)
- [Product surfaces](#product-surfaces)
- [Architecture](#architecture)
- [Tech stack](#tech-stack)
- [Repository layout](#repository-layout)
- [Quick start](#quick-start)
- [Environment variables](#environment-variables)
- [API reference](#api-reference)
- [Corpus pipeline](#corpus-pipeline)
- [Verification and quality gates](#verification-and-quality-gates)
- [Security and compliance](#security-and-compliance)
- [Deployment](#deployment)
- [Project status](#project-status)
- [Contributing](#contributing)
- [Legal disclaimer](#legal-disclaimer)
- [License](#license)

---

## Product surfaces

| Workspace | Who it is for | What it does |
| :--- | :--- | :--- |
| **Citizen** | Individuals handling an incident, FIR, notice or complaint | Guided intake, plain-language rights decoder, FIR/notice OCR analysis, charge breakdown (cognizable/bailable/punishment), violation finder, action roadmap, and downloadable complaint drafts. |
| **Advocate / Student** | Practising advocates and law students | IPC ↔ BNS, CrPC ↔ BNSS and Evidence Act ↔ BSA mapping, case-strategy and counter-argument matrices, procedural-lapse detection, and court-ready drafting with verified citations. |
| **Police / Investigating Officer** | Investigating officers and station staff | Incident-to-BNS section recommendations with cognizability and triability, stage-aware BNSS checklists, forensic/electronic-evidence prompts, and charge-sheet readiness checks. |
| **Privacy Center** | Every data principal | Purpose-wise consent, withdrawal, data export, and cascading account erasure under the DPDP Act, 2023 and DPDP Rules, 2025. |
| **Pricing** | Citizens and professionals | Free tier, Citizen Case Pack, Citizen Plus, Student and Advocate Pro plans with Razorpay checkout. Entitlements unlock only after server-side payment verification. |
| **Advocate directory** | Public | Neutral, user-initiated lookup filtered by city, court, language and practice area. No ratings, reviews, paid boosts or promotional CTAs. |

---

## Architecture

```text
┌───────────────────────────────────────────────────────────────────────────┐
│ Browser                                                                   │
│ Next.js 15 App Router · React 19 · TypeScript strict · Tailwind CSS       │
│ Public pages · auth · citizen / advocate / police / pricing / privacy    │
└──────────────────────────────────┬────────────────────────────────────────┘
                                   │ same-origin fetch, Supabase session cookie
                                   ▼
┌───────────────────────────────────────────────────────────────────────────┐
│ Next.js BFF and edge middleware                                           │
│  • fresh CSP nonce and hardened headers on every response                 │
│  • forwards the user's Supabase JWT; never the service-role key           │
│  • /api/v1/[...path] proxy · /api/export · server-only AI engine URL      │
└──────────────────────────────────┬────────────────────────────────────────┘
                                   │ HTTPS + Bearer JWT
                                   ▼
┌───────────────────────────────────────────────────────────────────────────┐
│ FastAPI Legal AI Engine                                                   │
│  JWT auth → rate limit → consent/quota → PII redaction → hybrid RAG       │
│  → LLM generation → deterministic citation verifier → PII rehydration     │
│  → tamper-evident audit log                                               │
└──────┬───────────────────┬────────────────────┬───────────────────────────┘
       │                   │                    │
       ▼                   ▼                    ▼
 Supabase Postgres   Supabase Storage     LLM + embeddings
 16 + pgvector        private bucket       Gemini / OpenAI / local endpoint
 RLS on every table
       │
       └── Razorpay checkout + webhooks (HMAC-SHA256, idempotent)
```

**Request lifecycle**

1. The browser authenticates with Supabase and calls the same-origin BFF.
2. Middleware attaches a per-request CSP nonce, refreshes the session where needed, and forwards the JWT.
3. FastAPI verifies the JWT, applies per-IP/per-user rate limits, and checks consent, subscription and case-pack entitlements in PostgreSQL.
4. Uploaded documents are validated by magic bytes, size and page count, then parsed with PyMuPDF and Tesseract OCR where required.
5. PII is tokenised, the redacted text is embedded and searched with hybrid FTS + vector RRF, and the LLM receives only redacted context.
6. The citation verifier checks every returned `(act_code, section_number)` pair against the corpus, attaches canonical text, and triggers one corrective regeneration if critical citations fail.
7. PII placeholders are rehydrated in memory, the response is returned, and the access is written to the audit log.

---

## Tech stack

| Layer | Technology |
| :--- | :--- |
| **Web** | Next.js 15 (App Router), React 19, TypeScript strict, Tailwind CSS 4, Zod, Vitest + Testing Library |
| **API** | Python 3.11+ (3.12 in production), FastAPI, Pydantic v2, Uvicorn, psycopg 3 |
| **Database** | Supabase PostgreSQL 16, `pgvector` HNSW, `tsvector` GIN, Row-Level Security |
| **Auth and storage** | Supabase Auth (JWT, HS256 or JWKS/ES256), private Supabase Storage bucket |
| **Retrieval** | Hierarchy-aware chunker, hybrid FTS + dense vector search, Reciprocal Rank Fusion, statutory crosswalk expansion, deterministic citation verifier |
| **OCR** | PyMuPDF for digital PDFs, Tesseract 5 (`eng`, `hin`, `kan`) for scanned documents |
| **LLM and embeddings** | Provider-agnostic adapter: Gemini, OpenAI or a local OpenAI-compatible endpoint; 1536-dimensional embeddings |
| **Payments** | Razorpay Orders and Subscriptions, constant-time HMAC-SHA256 webhook verification |
| **Delivery** | Multi-stage Docker image (non-root, health check, native OCR), Docker Compose staging stack, Vercel-compatible Next.js deployment |

---

## Repository layout

```text
.
├── apps/web/                       # Next.js 15 App Router frontend and BFF
│   ├── src/app/                    # public, auth, role workspaces, API proxy
│   ├── src/components/             # intake, analysis, drafting, pricing, privacy UI
│   ├── src/lib/                    # api, billing, security, supabase, server, export
│   ├── src/middleware.ts           # per-request CSP nonce + session handling
│   └── tests/                      # Vitest + Testing Library suites
├── services/ai-engine/             # FastAPI legal AI engine
│   ├── app/
│   │   ├── routes/                 # versioned /api/v1 endpoints
│   │   ├── security/               # JWT, entitlements, PII redaction, rate limits, uploads
│   │   ├── agents/                 # fact-extraction prompts, schemas, state machine
│   │   ├── orchestration/          # end-to-end analysis pipeline and store
│   │   ├── ocr/                    # PDF/image extraction
│   │   ├── privacy/                # consent, erasure, audit
│   │   ├── billing/                # Razorpay integration
│   │   ├── storage/                # private Supabase Storage client
│   │   └── llm/                    # provider adapter
│   ├── rag/                        # repository, retriever, verifier, normalization
│   ├── ingestion/                  # PDF parser, chunker, embedder, validator, CLI
│   ├── tests/                      # pytest: security, RAG, DPDP, billing, corpus
│   └── Dockerfile
├── supabase/
│   ├── migrations/                 # 001 schema → 004 billing
│   └── seed/                       # sample statutes and IPC↔BNS crosswalk
├── scripts/                        # RLS, schema, secrets, corpus, staging smoke
├── docs/                           # PRD, architecture, security, runbook, audit protocol
├── docker-compose.staging.yml
├── VERIFICATION_REPORT.md
└── package.json                    # npm workspace root
```

### Documentation

| Document | What it covers |
| :--- | :--- |
| [`docs/PRD.md`](docs/PRD.md) | Product scope, roles, law packs, pricing and BCI Rule 36 positioning |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System design, retrieval pipeline, database schema and RLS model |
| [`docs/SECURITY_AND_PRIVACY.md`](docs/SECURITY_AND_PRIVACY.md) | DPDP controls, OWASP hardening, upload isolation and payment security |
| [`docs/IMPLEMENTATION_PLAN.md`](docs/IMPLEMENTATION_PLAN.md) | Phase-by-phase build plan and definition of done |
| [`docs/VERIFICATION_AND_AUDIT.md`](docs/VERIFICATION_AND_AUDIT.md) | Six-layer adversarial verification protocol |
| [`VERIFICATION_REPORT.md`](VERIFICATION_REPORT.md) | Recorded commands, results and known limitations |
| [`docs/BREACH_RUNBOOK.md`](docs/BREACH_RUNBOOK.md) | CERT-In 6-hour and DPDP 72-hour incident response |

---

## Quick start

### Prerequisites

- **Node.js 20.9+** and npm
- **Python 3.11+** (3.12 recommended)
- **PostgreSQL 16** with `pgvector`, or a Supabase project
- **Tesseract 5** with `eng`, `hin` and `kan` data for local OCR (the Docker image includes them)
- **Docker** (optional, for the staging stack)
- Supabase, LLM/embeddings and Razorpay credentials for the full flow

### 1. Clone and install

```bash
git clone https://github.com/CVikasRaju/Justice.git
cd Justice
npm install
```

### 2. Configure the environment

```bash
cp .env.example .env
```

Fill the root `.env` with your Supabase, database, LLM, embeddings and Razorpay values. The engine reads this file automatically, and the verification scripts use it too.

Next.js reads its own project-level env file, so create **`apps/web/.env.local`** with only browser-safe values plus the server-only engine URL:

```dotenv
NEXT_PUBLIC_SUPABASE_URL=https://your-project-ref.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=your-anon-key
NEXT_PUBLIC_CONSENT_NOTICE_VERSION=2026-12-01
AI_ENGINE_BASE_URL=http://localhost:8000
```

> **Never** put `SUPABASE_SERVICE_ROLE_KEY`, `DATABASE_URL`, LLM keys or Razorpay secrets in `apps/web/.env.local` or any `NEXT_PUBLIC_*` variable. They belong in the root `.env`, which is git-ignored.

### 3. Apply the database migrations

With the Supabase CLI:

```bash
supabase link --project-ref <your-project-ref>
supabase db push
```

Or directly with `psql`, in filename order. Export the same connection string you put in `.env` first:

```bash
export DATABASE_URL="postgresql://postgres:password@host:5432/postgres"
for migration in supabase/migrations/*.sql; do
  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f "$migration"
done
```

The migrations assume Supabase's `auth.users` table and `auth.uid()` helper. `002_hybrid_search.sql` requires the `vector` extension.

### 4. Run the AI engine

```bash
cd services/ai-engine
python -m venv .venv
source .venv/bin/activate          # Windows Git Bash: source .venv/Scripts/activate
pip install -e ".[dev]"
uvicorn app.main:app --reload --port 8000
```

Check it:

```bash
curl -s http://localhost:8000/api/v1/health
```

OpenAPI docs are available at `http://localhost:8000/api/v1/docs` only when `ENVIRONMENT` is not `production`.

### 5. Run the web app

From the repository root:

```bash
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

### 6. Load the seed corpus

The engine needs statute data for retrieval. Validate and ingest the bundled sample first:

```bash
cd services/ai-engine
python -m ingestion.ingest_cli --dry-run
python -m ingestion.ingest_cli --embedder gemini
```

The CLI reads `DATABASE_URL` and the embedding settings from the root `.env`. Pass `--database-url` explicitly if you prefer to override it.

The bundled seed is a representative sample, not the full bare-Act corpus. Use the [corpus pipeline](#corpus-pipeline) to build and ingest the complete set.

---

## Environment variables

| Variable | Scope | Required | Purpose |
| :--- | :--- | :---: | :--- |
| `NEXT_PUBLIC_SUPABASE_URL` | Web (public) | Yes | Supabase project URL |
| `NEXT_PUBLIC_SUPABASE_ANON_KEY` | Web (public) | Yes | Browser-safe anon key, protected by RLS |
| `NEXT_PUBLIC_CONSENT_NOTICE_VERSION` | Web (public) | Yes | Notice version shown to users; must match the backend |
| `NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME` | Web (public) | No | DPDP Rule 9 grievance officer name |
| `NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL` | Web (public) | No | DPDP Rule 9 grievance email |
| `AI_ENGINE_BASE_URL` | Web (server) | Yes | Engine origin used only by the BFF proxy |
| `ENVIRONMENT` | Engine | Yes | `development` or `production`; production disables API docs |
| `CORS_ALLOWED_ORIGINS` | Engine | Yes | JSON array of allowed web origins |
| `DATABASE_URL` | Engine | Yes | Direct PostgreSQL connection for RAG, ingestion and billing |
| `SUPABASE_URL` | Engine | Yes | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | Engine only | Yes | Storage/admin operations; never expose to the browser |
| `SUPABASE_JWT_SECRET` | Engine | One of | HS256 verification secret |
| `SUPABASE_JWKS_URL` | Engine | One of | JWKS endpoint for ES256 projects |
| `SUPABASE_JWT_AUDIENCE` | Engine | No | Defaults to `authenticated` |
| `SUPABASE_STORAGE_BUCKET` | Engine | No | Private document bucket, default `case-documents` |
| `CONSENT_NOTICE_VERSION` | Engine | Yes | Backend consent notice version |
| `LLM_PROVIDER` | Engine | Yes | `gemini`, `openai` or a local compatible provider |
| `LLM_API_KEY` | Engine | Yes | Provider key with zero-retention terms |
| `LLM_MODEL` | Engine | Yes | Model identifier |
| `LLM_BASE_URL` | Engine | No | Override for local/self-hosted endpoints |
| `LLM_MAX_TOKENS` | Engine | No | Output token cap |
| `EMBEDDINGS_PROVIDER` | Engine | Yes | `gemini`, `openai` or `local` (offline tests only) |
| `EMBEDDINGS_API_KEY` | Engine | Yes* | Required for hosted embeddings |
| `EMBEDDINGS_MODEL` | Engine | Yes | Embedding model identifier |
| `EMBEDDINGS_DIMENSION` | Engine | Yes | Must match `vector(1536)` in the schema |
| `RAZORPAY_KEY_ID` | Engine | Billing | Razorpay API key id |
| `RAZORPAY_KEY_SECRET` | Engine | Billing | Razorpay API secret |
| `RAZORPAY_WEBHOOK_SECRET` | Engine | Billing | HMAC secret configured in the Razorpay dashboard |
| `RAZORPAY_PLAN_*` | Engine | Billing | Plan ids for Citizen Plus, Student and Advocate Pro |
| `MAX_UPLOAD_BYTES` | Engine | No | Upload cap, default 10 MB |
| `MAX_PDF_PAGES` | Engine | No | PDF page cap, default 30 |
| `RATE_LIMIT_*` | Engine | No | Free queries/day, AI/minute, OCR/10 min, auth/minute |
| `POSTGRES_USER` / `POSTGRES_PASSWORD` / `POSTGRES_DB` | Compose | Compose | Disposable local staging database |
| `UVICORN_WORKERS` | Compose | No | Engine worker count |
| `STAGING_ENGINE_URL` / `STAGING_WEB_URL` / `STAGING_ACCESS_TOKEN` | Smoke test | No | Live staging verification |

The complete, commented template lives in [`.env.example`](.env.example). Values marked **Engine** are server-side only and must never be exposed to the browser.

---

## API reference

All routes are versioned under `/api/v1`. Except for `health` and the Razorpay webhook, every route requires a Supabase bearer token. Browser clients call the same-origin BFF at `/api/v1/[...path]`; the engine URL is never exposed to the browser.

| Method | Endpoint | Purpose |
| :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Liveness, readiness and dependency health |
| `POST` | `/api/v1/cases` | Create a case workspace |
| `GET` | `/api/v1/cases/{case_id}` | Read an owned case |
| `DELETE` | `/api/v1/cases/{case_id}` | Delete an owned case and its data |
| `POST` | `/api/v1/cases/{case_id}/documents` | Upload and OCR a case document |
| `GET` | `/api/v1/documents/{document_id}` | Read owned document metadata |
| `DELETE` | `/api/v1/documents/{document_id}` | Delete an owned document |
| `POST` | `/api/v1/analysis/analyze` | Run intake classification, hybrid RAG and verified analysis |
| `POST` | `/api/v1/drafts/generate` | Generate a complaint, notice or pleading draft |
| `POST` | `/api/v1/ocr/analyze` | OCR and analyse an FIR, notice or order |
| `GET` | `/api/v1/profile` | Read the authenticated profile |
| `POST` | `/api/v1/profile/onboarding` | Complete role and jurisdiction onboarding |
| `GET` | `/api/v1/privacy/consent` | Read the consent ledger |
| `POST` | `/api/v1/privacy/consent` | Record or withdraw purpose-specific consent |
| `GET` | `/api/v1/privacy/export` | Export the user's data as JSON |
| `DELETE` | `/api/v1/privacy/erase-account` | Revoke sessions and cascade-erase the account |
| `POST` | `/api/v1/billing/checkout` | Create a Razorpay order or subscription |
| `POST` | `/api/v1/billing/razorpay-webhook` | Verify HMAC and unlock entitlements idempotently |

---

## Corpus pipeline

Ingestion is deterministic from official PDFs to verified database rows:

```text
official bare-Act PDF
        │
        ▼
ingestion/pdf_parser.py      strip running headers, page numbers, TOC leaders,
        │                    footnotes; preserve Section → Sub-section →
        │                    Proviso → Explanation; mark omitted clauses
        ▼
data/corpus/*.json           one deterministic record per section
        │
        ▼
scripts/validate_corpus.py   duplicates, empty/truncated text, missing metadata,
        │                    invalid statuses, dangling crosswalk targets
        ▼
ingestion/ingest_cli.py      chunk → embed → checkpoint → idempotent upsert
```

Supported sources include the Constitution of India, BNS 2023, BNSS 2023, BSA 2023, the IT Act 2000, the Consumer Protection Act 2019, and the NI Act 1881 (Section 138 focus), with IPC/CrPC/Evidence Act crosswalks.

```bash
cd services/ai-engine

# 1. Put official PDFs in the git-ignored raw directory
mkdir -p data/raw_pdfs

# 2. Parse and inspect
python -m ingestion.pdf_parser --source-dir data/raw_pdfs --output-dir data/corpus --dry-run
python -m ingestion.pdf_parser --source-dir data/raw_pdfs --output-dir data/corpus

# 3. Validate before writing to the database
python ../../scripts/validate_corpus.py --corpus data/corpus

# 4. Dry-run the ingestion plan
python -m ingestion.ingest_cli --source-dir data/corpus --dry-run

# 5. Ingest, resuming from a checkpoint if interrupted
python -m ingestion.ingest_cli \
  --source-dir data/corpus \
  --embedder gemini \
  --batch-size 64 \
  --checkpoint-file .ingestion_checkpoint.json
```

The CLI retries `429`/`5xx` embedding responses with capped exponential backoff, commits each batch, and upserts on `(act_code, section_number)`, so reruns are idempotent. Raw PDFs, parsed checkpoints and generated corpora are git-ignored.

---

## Verification and quality gates

Run the full gate set from a clean checkout:

```bash
# Web
npm run typecheck
npm run lint
npm test
npm run build

# Repository checks
npm run verify:rls
npm run verify:schema
npm run verify:secrets

# Engine
cd services/ai-engine
ruff check .
mypy app/ ingestion/ rag/
pytest -q
```

Latest recorded results (see [`VERIFICATION_REPORT.md`](VERIFICATION_REPORT.md) for commands, evidence and limitations):

| Gate | Result |
| :--- | :--- |
| `ruff check .` | **PASS** — all checks passed |
| `mypy app/ ingestion/ rag/` | **PASS** — 55 source files, 0 issues |
| `pytest -q` | **PASS** — 126 passed, 3 skipped (native Tesseract absent on the host) |
| `npm run typecheck` | **PASS** — 0 errors |
| `npm run lint` | **PASS** — 0 errors, 0 warnings |
| `npm test` | **PASS** — 16 files, 65 tests |
| `npm run build` | **PASS** — 14 routes, middleware bundled at 109 kB |
| `npm run verify:rls` | **PASS** — 12/12 tables have RLS and at least one policy |
| `npm run verify:schema` | **PASS** — all four migrations apply, 12 tables verified |
| `npm run verify:secrets` | **PASS** — no live credentials, no service-role key in the web app |
| `docker compose -f docker-compose.staging.yml config --quiet` | **PASS** |
| Live CSP header check | **PASS** — distinct nonces, no `unsafe-inline` or `unsafe-eval` in `script-src` |

**OCR tests:** the three OCR tests skip on a host without Tesseract by design. The Docker `test` stage sets `REQUIRE_TESSERACT=1`, so a missing binary or language pack becomes a hard failure rather than a skip.

---

## Security and compliance

### Data protection (DPDP Act 2023 and Rules 2025)

- **Versioned consent ledger** with purpose codes such as `LEGAL_CASE_PROCESSING` and `DOCUMENT_OCR`. Withdrawal immediately blocks affected AI and OCR routes before quota or model execution.
- **PII redaction before inference.** Deterministic session tokens replace Aadhaar, PAN, phone, email, bank and address identifiers. Only redacted text reaches external providers; rehydration happens in memory for the authenticated owner.
- **Cascading erasure.** Sessions are revoked, private storage objects deleted, case rows hard-deleted, and only anonymised billing records plus tamper-evident audit logs are retained.
- **Audit trail.** Document uploads, case reads, privilege changes, failed auth and erasure events are written by the backend and protected against update/delete by database triggers.
- **Rule 9 grievance officer.** Set `NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME` and `NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL` to publish an honest contact channel in `/privacy`.
- **Breach readiness.** [`docs/BREACH_RUNBOOK.md`](docs/BREACH_RUNBOOK.md) covers the CERT-In 6-hour report and the DPDP 72-hour notification workflow.

### Application hardening

- **RLS on every table** with owner-scoped policies, public read only for verified statutes, and no client writes to subscriptions or audit logs.
- **Key isolation.** The service-role key and database URL exist only in the engine; the browser receives the anon key and the user's JWT, and RLS enforces access.
- **Nonce-based CSP.** A fresh base64 nonce per request, forwarded as `x-nonce`. Production `script-src` is `'self' 'nonce-…' 'strict-dynamic' https://checkout.razorpay.com` with no `unsafe-inline` or `unsafe-eval`.
- **Security headers.** HSTS with preload, `X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, strict referrer policy, and a restrictive permissions policy.
- **Upload safety.** Magic-byte validation, MIME allow-list, 10 MB and 30-page caps, randomised filenames, EXIF stripping and short-lived signed URLs.
- **Server-side paywalls.** Entitlements are checked against PostgreSQL on every protected route. A client redirect never unlocks a plan.
- **Webhook integrity.** Razorpay signatures are verified with constant-time HMAC-SHA256 and processed idempotently by payment/event id.
- **Prompt-injection boundaries.** Untrusted document text is delimited as data, outputs are schema-validated, and citations are verified after generation.
- **Rate limiting.** Separate per-IP/per-user limits for auth, free queries, paid AI calls and OCR uploads.

### BCI Rule 36

The advocate directory is a neutral, user-initiated lookup. It deliberately has **no ratings, reviews, testimonials, paid boosts, featured placements or "Hire Now" CTAs**, and it displays only the fields permitted for a professional listing.

---

## Deployment

### Engine container

```bash
docker build -t nyayasetu/ai-engine:latest services/ai-engine
docker run --rm --env-file .env -p 8000:8000 nyayasetu/ai-engine:latest
```

The runtime image is `python:3.12-slim`, installs Tesseract with `eng`, `hin` and `kan`, runs as the non-root `appuser`, exposes port 8000, and health-checks `/api/v1/health`.

Run the OCR-enforcing test stage:

```bash
docker build --target test -t nyayasetu/ai-engine:test services/ai-engine
docker run --rm nyayasetu/ai-engine:test
```

### Local staging stack

```bash
docker compose -f docker-compose.staging.yml up --build
```

This starts a disposable `pgvector/pgvector:pg16` database and the engine on port 8000. Required values (`POSTGRES_*`, `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `CORS_ALLOWED_ORIGINS`) are interpolated from your shell or root `.env`; none are committed. Apply the migrations to the staging database before exercising database-backed routes.

### Web app

Deploy `apps/web` to any Next.js-compatible host (Vercel is the reference target). Set the public Supabase variables and `AI_ENGINE_BASE_URL`, then build with `npm run build`. The nonce CSP requires middleware and dynamic rendering — do not use a static export.

### Production checklist

- [ ] `ENVIRONMENT=production` (disables API docs and OpenAPI)
- [ ] Strong, unique Supabase, database, JWT and Razorpay secrets in the platform secret store
- [ ] `CORS_ALLOWED_ORIGINS` restricted to the production web origin
- [ ] All migrations applied and the full official corpus ingested
- [ ] Supabase storage bucket private, with signed URL access only
- [ ] LLM/embedding providers configured for zero data retention
- [ ] Grievance officer values set
- [ ] Razorpay webhook URL and secret configured, plan ids verified
- [ ] `scripts/staging_smoke_test.py` run against staging
- [ ] Breach runbook owners and escalation contacts confirmed

### Staging smoke test

```bash
STAGING_ENGINE_URL=https://engine-staging.example \
STAGING_WEB_URL=https://staging.example \
STAGING_ACCESS_TOKEN=... \
python scripts/staging_smoke_test.py
```

It checks health, disabled production docs, CSP nonce rotation, hardened headers, four hybrid-RAG citation mappings and rejection of a forged Razorpay webhook. Without an access token the authenticated RAG checks are reported as skipped.

---

## Project status

| Phase | Scope | Status |
| :--- | :--- | :---: |
| 0 | Repository scaffolding, security baseline, PostgreSQL schema and RLS | ✅ Complete |
| 1 | Hierarchy-aware ingestion, hybrid RRF retrieval, citation verifier | ✅ Complete |
| 2 | FastAPI orchestrator, PII redaction, secure OCR, DPDP privacy controls | ✅ Complete |
| 3 | Next.js application and citizen / advocate / police workspaces | ✅ Complete |
| 4 | Razorpay monetization, webhooks and server-side paywalls | ✅ Complete |
| 5 | End-to-end verification and adversarial security audit | ✅ Complete |
| 6 | Production containers, nonce CSP, bare-Act PDF pipeline, DPDP operations | ✅ Complete |

**Next up**

- Ingest the complete official bare-Act PDF corpus (the committed seed is a 57-section sample).
- Run the staging smoke test against a live deployment.
- Add CI to run the full verification gate set on every pull request.
- Expand the interface beyond English and grow the state-specific property and tenancy law packs.

---

## Contributing

1. Create a branch: `git switch -c feat/your-change`.
2. Keep the existing contracts: TypeScript strict, Python type hints, Pydantic v2, Zod at API boundaries, and no secrets in code or logs.
3. Add tests for new behaviour, then run the relevant gates from [Verification and quality gates](#verification-and-quality-gates).
4. Do not weaken RLS, CSP, consent checks, paywalls, webhook verification or the BCI Rule 36 directory rules.
5. Open a pull request describing the behaviour change and the verification output.

Questions or security reports: open a private security advisory rather than a public issue, and do not include personal data or live credentials in reports.

---

## Legal disclaimer

NyayaSetu AI provides **legal information, drafting assistance and compliance support**. It is not a law firm, does not create an advocate-client relationship, and does not practise law. AI-generated content can be incomplete or wrong even with verified citations, because applying law to facts requires professional judgement. Always consult a qualified advocate before acting on an output, filing a document or relying on it in court. The advocate directory is a neutral information service and does not solicit work or recommend any advocate.

---

## License

No open-source license has been granted for this repository. The source is published for review and evaluation; all rights are reserved by the author. Contact the repository owner before redistributing it or using it commercially.
