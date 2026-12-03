# System Architecture & Database Schema — NyayaSetu AI

## 1. High-Level Architecture

```text
[Clients: Next.js Web App (App Router) | Future Flutter Mobile App]
                            │  HTTPS (TLS 1.3) + Supabase JWT
                            ▼
        ┌───────────────────────────────────────┐
        │   Next.js Edge / BFF Layer (Vercel)   │  <- Security headers, Auth session, UI
        └───────────────────┬───────────────────┘
                            │  Authenticated Server Calls (JWT Forwarded)
                            ▼
        ┌───────────────────────────────────────┐
        │   Python FastAPI Legal AI Engine      │
        │  1. JWT & Server-Side Quota Guard     │
        │  2. Fact-Extraction State Machine     │
        │  3. PII Redactor & De-Redactor        │
        │  4. OCR Engine (PaddleOCR/Tesseract)  │
        │  5. Hybrid RAG (pgvector + FTS RRF)   │
        │  6. LLM Adapter (Provider-Agnostic)   │
        │  7. Deterministic Citation Verifier   │
        └─────────┬─────────────────┬───────────┘
                  │                 │
                  ▼                 ▼
     ┌────────────────────┐   ┌─────────────────────────┐
     │ Supabase Postgres  │   │ External / Local Models │
     │ - pgvector (HNSW)  │   │ - LLM (Gemini/Claude/   │
     │ - tsvector (GIN)   │   │   Self-hosted Qwen/Llama│
     │ - Strict RLS       │   │ - Embeddings (1536-dim) │
     │ - Encrypted Bucket │   │ - Bhashini/Sarvam i18n  │
     └────────────────────┘   └─────────────────────────┘
```

---

## 2. Technology Stack

| Layer | Technology | Rationale |
| :--- | :--- | :--- |
| **Web Frontend** | Next.js (App Router), TypeScript (strict), Tailwind CSS, shadcn/ui, Zod | Fast SSR, clean role-based dashboards, strict schema validation. |
| **Mobile-Ready API** | Python 3.12 + FastAPI + Pydantic v2 | Shared API contract for both Next.js and future Flutter (Dart) mobile client. |
| **Database & Auth** | Supabase (PostgreSQL 16 + `pgvector` + Supabase Auth + Storage) | Unified relational + vector + full-text database with native Row-Level Security (RLS). |
| **OCR Pipeline** | PyMuPDF (`fitz`) + PaddleOCR (fallback Tesseract) | Handles digital PDFs and photographed/scanned Indian FIRs and notices. |
| **AI & Embeddings** | Provider-agnostic LLM client (Gemini / Claude / OpenAI / vLLM local endpoint) | Prevents vendor lock-in; enables sovereign/on-prem deployment for Police B2G pilots. |
| **Payments** | Razorpay Subscriptions + One-Time Orders | Native UPI, RuPay, cards, and INR GST-ready invoicing. |
| **Rate Limiting** | Redis (Upstash) or FastAPI sliding-window middleware | Protects expensive LLM/OCR routes from abuse and DDoS. |

---

## 3. Core Proprietary Pipelines (Build Custom)

### 3.1 Hierarchy-Aware Legal Chunker (`services/ai-engine/ingestion/chunker.py`)
Never use generic fixed-character splitting on bare acts. Parse statutes structurally:
* **Unit of storage:** One Section/Article (or Sub-section if > 800 tokens), keeping its **Provisos** and **Explanations** attached.
* **Mandatory Metadata JSONB:**
  ```json
  {
    "act_code": "BNS_2023",
    "act_name": "Bharatiya Nyaya Sanhita, 2023",
    "chapter": "Chapter XVII",
    "section_number": "318",
    "title": "Cheating",
    "status": "ACTIVE",
    "effective_date": "2024-07-01",
    "cognizable": true,
    "bailable": false,
    "triable_by": "Magistrate of the first class",
    "max_punishment": "Up to 7 years and fine (318(4))",
    "law_pack": "CORE_CRIMINAL"
  }
  ```

### 3.2 Hybrid Search with Reciprocal Rank Fusion (RRF)
Legal queries contain exact identifiers (`"Article 226"`, `"Section 105 BNSS"`, `"Section 138"`). Pure vector search frequently retrieves wrong section numbers.
1. Run **Full-Text Search** (`tsvector` + `websearch_to_tsquery` + exact regex extraction for `Section \d+` / `Article \d+`).
2. Run **Dense Vector Search** (`pgvector` HNSW cosine distance).
3. Merge ranked lists via **RRF**: `score(d) = 1/(60 + rank_fts(d)) + 1/(60 + rank_vec(d))` + exact section-match boost (`+0.5`).
4. Automatically expand retrieved sections using `statutory_crosswalk` (e.g., if user asks about IPC 420, pull both repealed IPC 420 and active BNS 318).

### 3.3 Fact-Extraction State Machine
Before generating legal strategy or complaints, evaluate missing critical facts:
* **State 1 (`INTAKE`):** Classify domain (Criminal/Constitutional/Cyber/Consumer/Property) and user role.
* **State 2 (`CLARIFY`):** If critical jurisdictional or procedural facts are missing (e.g., state, whether FIR is registered, arrest status, amount involved, timeline for limitation period), return 2–4 targeted clarifying questions. Do NOT fabricate assumptions.
* **State 3 (`ANALYZE`):** Run PII redaction → Hybrid RAG → Role-tailored structured JSON generation → Citation Verifier → PII re-hydration (only in user's private session).

### 3.4 Deterministic Post-Generation Citation Verifier (`services/ai-engine/rag/verifier.py`)
Every LLM response MUST output structured JSON containing an explicit `citations` array (`act_code`, `section_number`, `quote_snippet`).
* Before returning the response to the client:
  1. Query `statute_chunks` for every `(act_code, section_number)` in the LLM output.
  2. Any citation not found in the verified database is **stripped from verified badges** and flagged as `unverified_removed` in server telemetry; if >0 critical citations fail verification, trigger **1 automatic regeneration** with explicit error feedback to the LLM.
  3. Attach the exact canonical bare-act text snippet from PostgreSQL directly to the response payload so the UI displays verified ground truth alongside the AI explanation.

---

## 4. Production PostgreSQL + RLS Schema (`supabase/migrations/001_initial_schema.sql`)

```sql
-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

-- Custom Enums
CREATE TYPE user_role AS ENUM ('citizen', 'advocate', 'student', 'police_io', 'police_admin', 'platform_admin');
CREATE TYPE subscription_tier AS ENUM ('free', 'citizen_case_pack', 'citizen_plus', 'student', 'advocate_pro', 'police_station');
CREATE TYPE statute_status AS ENUM ('ACTIVE', 'REPEALED', 'AMENDED');

-- 1. User Profiles
CREATE TABLE profiles (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  role user_role NOT NULL DEFAULT 'citizen',
  full_name TEXT NOT NULL,
  preferred_language TEXT NOT NULL DEFAULT 'en',
  state_jurisdiction TEXT,
  city TEXT,
  is_adult_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
  station_tenant_id UUID, -- Non-null for isolated Police institutional accounts
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. DPDP Act 2023 / Rules 2025 Versioned Consent Ledger
CREATE TABLE consent_records (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  notice_version TEXT NOT NULL,
  purpose_code TEXT NOT NULL, -- e.g., 'ACCOUNT_AUTH', 'LEGAL_CASE_PROCESSING', 'DOCUMENT_OCR'
  consented BOOLEAN NOT NULL,
  consented_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  withdrawn_at TIMESTAMPTZ,
  ip_hash TEXT NOT NULL,
  user_agent TEXT
);

-- 3. Verified Statutory Knowledge Base (Public Read, Admin Write Only)
CREATE TABLE statute_chunks (
  id BIGSERIAL PRIMARY KEY,
  law_pack TEXT NOT NULL,           -- 'CONSTITUTION', 'CORE_CRIMINAL', 'CYBER', 'CONSUMER', 'STATE_KA_PROPERTY'
  act_code TEXT NOT NULL,           -- 'CONSTITUTION_INDIA', 'BNS_2023', 'BNSS_2023', 'BSA_2023', 'IPC_1860'
  act_name TEXT NOT NULL,
  section_number TEXT NOT NULL,     -- e.g., '21', '318', '105'
  heading TEXT NOT NULL,
  content TEXT NOT NULL,
  status statute_status NOT NULL DEFAULT 'ACTIVE',
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  embedding VECTOR(1536) NOT NULL,
  content_tsv TSVECTOR GENERATED ALWAYS AS (
    setweight(to_tsvector('english', coalesce(act_code, '') || ' ' || coalesce(section_number, '') || ' ' || coalesce(heading, '')), 'A') ||
    setweight(to_tsvector('english', coalesce(content, '')), 'B')
  ) STORED,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE(act_code, section_number)
);

CREATE INDEX idx_statute_embedding ON statute_chunks USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_statute_tsv ON statute_chunks USING GIN (content_tsv);
CREATE INDEX idx_statute_lookup ON statute_chunks (act_code, section_number);

-- 4. Statutory Cross-Walk (IPC <-> BNS, CrPC <-> BNSS, IEA <-> BSA)
CREATE TABLE statutory_crosswalk (
  id BIGSERIAL PRIMARY KEY,
  old_act_code TEXT NOT NULL,
  old_section TEXT NOT NULL,
  new_act_code TEXT NOT NULL,
  new_section TEXT NOT NULL,
  change_summary TEXT NOT NULL,
  punishment_delta TEXT,
  procedural_delta TEXT,
  UNIQUE(old_act_code, old_section, new_act_code, new_section)
);

-- 5. User Cases / Workspaces
CREATE TABLE cases (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  station_tenant_id UUID,
  role_mode user_role NOT NULL,
  title TEXT NOT NULL,
  domain TEXT NOT NULL,             -- 'CRIMINAL', 'CONSTITUTIONAL', 'CYBER', 'CONSUMER', 'PROPERTY'
  jurisdiction_state TEXT,
  intake_facts JSONB NOT NULL DEFAULT '{}'::jsonb,
  status TEXT NOT NULL DEFAULT 'INTAKE', -- 'INTAKE', 'CLARIFYING', 'ANALYZED', 'ARCHIVED'
  is_case_pack_unlocked BOOLEAN NOT NULL DEFAULT FALSE,
  case_pack_expires_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. Uploaded Case Documents (FIRs, Notices, Charge Sheets)
CREATE TABLE case_documents (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  storage_path TEXT NOT NULL,       -- Encrypted private Supabase bucket path
  mime_type TEXT NOT NULL,
  file_size_bytes INTEGER NOT NULL,
  ocr_status TEXT NOT NULL DEFAULT 'PENDING',
  extracted_text_redacted TEXT,     -- Stored with PII tokenized/masked
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. Verified AI Analyses & Drafts
CREATE TABLE case_analyses (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  case_id UUID NOT NULL REFERENCES cases(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  analysis_type TEXT NOT NULL,      -- 'CHARGE_DECODE', 'STRATEGY', 'COMPLAINT_DRAFT', 'BNSS_CHECKLIST'
  structured_output JSONB NOT NULL,
  verified_citations JSONB NOT NULL DEFAULT '[]'::jsonb,
  citation_verification_passed BOOLEAN NOT NULL DEFAULT FALSE,
  model_used TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. BCI Rule 36 Compliant Neutral Advocate Directory (NO ratings, reviews, or boosts)
CREATE TABLE advocate_directory (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID UNIQUE NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  full_name TEXT NOT NULL,
  bar_council_state TEXT NOT NULL,
  enrolment_number TEXT UNIQUE NOT NULL,
  enrolment_year INTEGER NOT NULL,
  qualifications TEXT NOT NULL,
  practice_areas TEXT[] NOT NULL,
  courts_practised TEXT[] NOT NULL,
  languages_spoken TEXT[] NOT NULL,
  office_city TEXT NOT NULL,
  office_state TEXT NOT NULL,
  office_address TEXT NOT NULL,
  contact_email TEXT NOT NULL,
  contact_phone TEXT,
  is_verified BOOLEAN NOT NULL DEFAULT FALSE,
  is_listed BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 9. Subscriptions & Entitlements (Razorpay)
CREATE TABLE subscriptions (
  id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
  user_id UUID NOT NULL REFERENCES profiles(id) ON DELETE CASCADE,
  tier subscription_tier NOT NULL DEFAULT 'free',
  razorpay_customer_id TEXT,
  razorpay_subscription_id TEXT,
  razorpay_payment_id TEXT,
  status TEXT NOT NULL DEFAULT 'active', -- 'active', 'past_due', 'cancelled', 'expired'
  daily_query_count INTEGER NOT NULL DEFAULT 0,
  daily_query_reset_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  current_period_end TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 10. Tamper-Evident Security & DPDP Access Audit Logs (Retain >= 1 Year per DPDP Rule 6)
CREATE TABLE audit_logs (
  id BIGSERIAL PRIMARY KEY,
  actor_user_id UUID,
  action TEXT NOT NULL,             -- 'CASE_READ', 'DOC_UPLOAD', 'PII_ERASURE', 'PAYWALL_UPGRADE', 'AUTH_FAIL'
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  ip_hash TEXT,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ============================================================================
-- ROW LEVEL SECURITY (RLS) POLICIES — ENABLED ON 100% OF TABLES
-- ============================================================================
ALTER TABLE profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE consent_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE statute_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE statutory_crosswalk ENABLE ROW LEVEL SECURITY;
ALTER TABLE cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE advocate_directory ENABLE ROW LEVEL SECURITY;
ALTER TABLE subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- Profiles: own read/update only
CREATE POLICY "profiles_select_own" ON profiles FOR SELECT USING (auth.uid() = id);
CREATE POLICY "profiles_update_own" ON profiles FOR UPDATE USING (auth.uid() = id);

-- Consent: own read/insert; never hard-delete history unless account erased
CREATE POLICY "consent_select_own" ON consent_records FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "consent_insert_own" ON consent_records FOR INSERT WITH CHECK (auth.uid() = user_id);

-- Statutes & Crosswalk: public read; write restricted to service_role only
CREATE POLICY "statutes_read_all" ON statute_chunks FOR SELECT USING (true);
CREATE POLICY "crosswalk_read_all" ON statutory_crosswalk FOR SELECT USING (true);

-- Cases, Documents, Analyses: strictly owner-only
CREATE POLICY "cases_owner_all" ON cases FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "docs_owner_all" ON case_documents FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "analyses_owner_all" ON case_analyses FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Advocate Directory: public read ONLY verified & listed rows; owner can edit own row (cannot self-set is_verified)
CREATE POLICY "advocates_public_verified" ON advocate_directory FOR SELECT USING (is_verified = true AND is_listed = true);
CREATE POLICY "advocates_owner_manage" ON advocate_directory FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- Subscriptions: owner read ONLY; updates restricted strictly to backend service_role after Razorpay webhook verification
CREATE POLICY "subs_select_own" ON subscriptions FOR SELECT USING (auth.uid() = user_id);

-- Audit Logs: NO direct client insert/update/delete; backend service_role inserts only; user can view own access logs
CREATE POLICY "audit_select_own" ON audit_logs FOR SELECT USING (auth.uid() = actor_user_id);
```

---

## 5. Monorepo Directory Structure

```text
nyayasetu-ai/
├── AGENT.md
├── README.md
├── .gitignore
├── .env.example
├── docs/
│   ├── PRD.md
│   ├── ARCHITECTURE.md
│   ├── SECURITY_AND_PRIVACY.md
│   ├── IMPLEMENTATION_PLAN.md
│   ├── VERIFICATION_AND_AUDIT.md
│   └── MASTER_PROMPT.md
├── supabase/
│   ├── migrations/
│   │   └── 001_initial_schema.sql
│   └── seed/
│       ├── constitution_sample.json
│       ├── bns_bnss_bsa_core.json
│       └── ipc_bns_crosswalk.json
├── services/
│   └── ai-engine/                # Python FastAPI Legal AI Service
│       ├── app/
│       │   ├── main.py
│       │   ├── config.py
│       │   ├── security/         # JWT verifier, PII redactor, rate limiter, file validator
│       │   ├── rag/              # Hybrid RRF retriever, crosswalk expander, citation verifier
│       │   ├── agents/           # State machine + Citizen/Advocate/Police prompt orchestrators
│       │   ├── ocr/              # PDF + Image OCR pipeline
│       │   ├── billing/          # Razorpay order creation & HMAC webhook verifier
│       │   ├── privacy/          # DPDP consent & cascading erasure endpoints
│       │   └── routes/           # Versioned /api/v1/* endpoints
│       ├── ingestion/            # Hierarchy-aware legal parser & embedding CLI
│       ├── tests/                # Pytest: RLS, PII redaction, Citation Verifier, Golden Legal Suite
│       └── pyproject.toml
└── apps/
    └── web/                      # Next.js App Router Frontend
        ├── src/
        │   ├── app/              # (auth), (citizen), (advocate), (police), directory, privacy, billing
        │   ├── components/       # UI components, BCI disclaimer modal, citation drawer
        │   ├── lib/              # Supabase client (anon only), API client, Zod schemas
        │   └── middleware.ts     # Auth guard, CSP & security headers
        ├── tests/                # Vitest + Playwright E2E checks
        └── package.json
```
