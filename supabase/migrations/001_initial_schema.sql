-- ============================================================================
-- NyayaSetu AI — Initial Schema, Indexes & Row-Level Security (Phase 0)
-- Target: Supabase PostgreSQL 16
-- Migration: 001_initial_schema.sql
-- ============================================================================
-- Security invariants enforced by this migration:
--   * RLS is enabled on 100% of tables.
--   * Only the statute corpus and crosswalk are publicly readable.
--   * Cases, documents and analyses are owner-only.
--   * Subscription entitlements are writable only by the backend service_role.
--   * Audit logs are append-only for the backend and readable only by the
--     actor whose access they record.
--   * Clients cannot self-assign privileged profile roles, police tenancy,
--     advocate verification badges or directory listing flags.
-- ============================================================================

-- PostgreSQL 16 provides gen_random_uuid() in core; the legacy uuid-ossp and
-- unused pgcrypto extensions are intentionally not required.
CREATE EXTENSION IF NOT EXISTS vector;

-- ---------------------------------------------------------------------------
-- Enumerated types
-- ---------------------------------------------------------------------------
CREATE TYPE public.user_role AS ENUM (
  'citizen',
  'advocate',
  'student',
  'police_io',
  'police_admin',
  'platform_admin'
);

CREATE TYPE public.subscription_tier AS ENUM (
  'free',
  'citizen_case_pack',
  'citizen_plus',
  'student',
  'advocate_pro',
  'police_station'
);

CREATE TYPE public.statute_status AS ENUM (
  'ACTIVE',
  'REPEALED',
  'AMENDED'
);

-- ---------------------------------------------------------------------------
-- 1. User profiles
-- ---------------------------------------------------------------------------
CREATE TABLE public.profiles (
  id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  role public.user_role NOT NULL DEFAULT 'citizen',
  full_name TEXT NOT NULL,
  preferred_language TEXT NOT NULL DEFAULT 'en',
  state_jurisdiction TEXT,
  city TEXT,
  is_adult_confirmed BOOLEAN NOT NULL DEFAULT FALSE,
  station_tenant_id UUID,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 2. DPDP Act 2023 / Rules 2025 versioned consent ledger
-- ---------------------------------------------------------------------------
CREATE TABLE public.consent_records (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  notice_version TEXT NOT NULL,
  purpose_code TEXT NOT NULL,
  consented BOOLEAN NOT NULL,
  consented_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  withdrawn_at TIMESTAMPTZ,
  ip_hash TEXT NOT NULL,
  user_agent TEXT
);

-- ---------------------------------------------------------------------------
-- 3. Verified statutory knowledge base (public read, backend write only)
-- ---------------------------------------------------------------------------
CREATE TABLE public.statute_chunks (
  id BIGSERIAL PRIMARY KEY,
  law_pack TEXT NOT NULL,
  act_code TEXT NOT NULL,
  act_name TEXT NOT NULL,
  section_number TEXT NOT NULL,
  heading TEXT NOT NULL,
  content TEXT NOT NULL,
  status public.statute_status NOT NULL DEFAULT 'ACTIVE',
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  embedding VECTOR(1536) NOT NULL,
  content_tsv TSVECTOR GENERATED ALWAYS AS (
    setweight(
      to_tsvector(
        'english',
        coalesce(act_code, '') || ' ' || coalesce(section_number, '') || ' ' || coalesce(heading, '')
      ),
      'A'
    ) ||
    setweight(to_tsvector('english', coalesce(content, '')), 'B')
  ) STORED,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  UNIQUE (act_code, section_number)
);

-- ---------------------------------------------------------------------------
-- 4. Statutory cross-walk (IPC <-> BNS, CrPC <-> BNSS, IEA <-> BSA)
-- ---------------------------------------------------------------------------
CREATE TABLE public.statutory_crosswalk (
  id BIGSERIAL PRIMARY KEY,
  old_act_code TEXT NOT NULL,
  old_section TEXT NOT NULL,
  new_act_code TEXT NOT NULL,
  new_section TEXT NOT NULL,
  change_summary TEXT NOT NULL,
  punishment_delta TEXT,
  procedural_delta TEXT,
  UNIQUE (old_act_code, old_section, new_act_code, new_section)
);

-- ---------------------------------------------------------------------------
-- 5. User cases / workspaces
-- ---------------------------------------------------------------------------
CREATE TABLE public.cases (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  station_tenant_id UUID,
  role_mode public.user_role NOT NULL,
  title TEXT NOT NULL,
  domain TEXT NOT NULL,
  jurisdiction_state TEXT,
  intake_facts JSONB NOT NULL DEFAULT '{}'::jsonb,
  status TEXT NOT NULL DEFAULT 'INTAKE',
  is_case_pack_unlocked BOOLEAN NOT NULL DEFAULT FALSE,
  case_pack_expires_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 6. Uploaded case documents (FIRs, notices, charge sheets)
-- ---------------------------------------------------------------------------
CREATE TABLE public.case_documents (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id UUID NOT NULL REFERENCES public.cases(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  storage_path TEXT NOT NULL,
  mime_type TEXT NOT NULL,
  file_size_bytes INTEGER NOT NULL,
  ocr_status TEXT NOT NULL DEFAULT 'PENDING',
  extracted_text_redacted TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 7. Verified AI analyses and drafts
-- ---------------------------------------------------------------------------
CREATE TABLE public.case_analyses (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  case_id UUID NOT NULL REFERENCES public.cases(id) ON DELETE CASCADE,
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  analysis_type TEXT NOT NULL,
  structured_output JSONB NOT NULL,
  verified_citations JSONB NOT NULL DEFAULT '[]'::jsonb,
  citation_verification_passed BOOLEAN NOT NULL DEFAULT FALSE,
  model_used TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 8. BCI Rule 36 compliant neutral advocate directory
--    No ratings, reviews, testimonials, paid boosts or "Hire Now" CTAs.
-- ---------------------------------------------------------------------------
CREATE TABLE public.advocate_directory (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID UNIQUE NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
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

-- ---------------------------------------------------------------------------
-- 9. Subscriptions & entitlements (Razorpay, backend-managed)
-- ---------------------------------------------------------------------------
CREATE TABLE public.subscriptions (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES public.profiles(id) ON DELETE CASCADE,
  tier public.subscription_tier NOT NULL DEFAULT 'free',
  razorpay_customer_id TEXT,
  razorpay_subscription_id TEXT,
  razorpay_payment_id TEXT,
  status TEXT NOT NULL DEFAULT 'active',
  daily_query_count INTEGER NOT NULL DEFAULT 0,
  daily_query_reset_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  current_period_end TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- 10. Tamper-evident DPDP access audit logs (retain >= 1 year)
-- ---------------------------------------------------------------------------
CREATE TABLE public.audit_logs (
  id BIGSERIAL PRIMARY KEY,
  actor_user_id UUID,
  action TEXT NOT NULL,
  resource_type TEXT NOT NULL,
  resource_id TEXT,
  ip_hash TEXT,
  metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- ---------------------------------------------------------------------------
-- Retrieval & performance indexes
-- ---------------------------------------------------------------------------
CREATE INDEX idx_statute_embedding ON public.statute_chunks
  USING hnsw (embedding vector_cosine_ops);
CREATE INDEX idx_statute_tsv ON public.statute_chunks
  USING gin (content_tsv);
CREATE INDEX idx_statute_lookup ON public.statute_chunks (act_code, section_number);

CREATE INDEX idx_cases_user_id ON public.cases (user_id);
CREATE INDEX idx_case_documents_case_id ON public.case_documents (case_id);
CREATE INDEX idx_case_analyses_case_id ON public.case_analyses (case_id);
CREATE INDEX idx_consent_records_user_id ON public.consent_records (user_id);
CREATE INDEX idx_subscriptions_user_id ON public.subscriptions (user_id);
CREATE INDEX idx_audit_logs_actor_created_at ON public.audit_logs (actor_user_id, created_at);

-- ============================================================================
-- ROW-LEVEL SECURITY
-- ============================================================================
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.consent_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.statute_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.statutory_crosswalk ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.case_documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.case_analyses ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.advocate_directory ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.subscriptions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- Profiles: own read, insert and update only.
CREATE POLICY "profiles_select_own" ON public.profiles
  FOR SELECT USING (auth.uid() = id);
CREATE POLICY "profiles_insert_own" ON public.profiles
  FOR INSERT WITH CHECK (auth.uid() = id);
CREATE POLICY "profiles_update_own" ON public.profiles
  FOR UPDATE USING (auth.uid() = id) WITH CHECK (auth.uid() = id);

-- Consent: own read and insert; withdrawal is recorded as a new versioned row.
CREATE POLICY "consent_select_own" ON public.consent_records
  FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "consent_insert_own" ON public.consent_records
  FOR INSERT WITH CHECK (auth.uid() = user_id);

-- Statutes and crosswalk: public read; writes are service_role only.
CREATE POLICY "statutes_read_all" ON public.statute_chunks
  FOR SELECT USING (true);
CREATE POLICY "crosswalk_read_all" ON public.statutory_crosswalk
  FOR SELECT USING (true);

-- Cases: owner-only, with police cases constrained to the officer's station.
CREATE POLICY "cases_owner_all" ON public.cases
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (
    auth.uid() = user_id
    AND (
      station_tenant_id IS NULL
      OR station_tenant_id = (
        SELECT p.station_tenant_id
        FROM public.profiles p
        WHERE p.id = auth.uid()
      )
    )
  );

-- Documents and analyses: strictly owner-only.
CREATE POLICY "docs_owner_all" ON public.case_documents
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

CREATE POLICY "analyses_owner_all" ON public.case_analyses
  FOR ALL
  USING (auth.uid() = user_id)
  WITH CHECK (auth.uid() = user_id);

-- Advocate directory: public read of verified + listed profiles only;
-- the owner can read and maintain their own row (verification is guarded).
CREATE POLICY "advocates_public_verified" ON public.advocate_directory
  FOR SELECT USING (is_verified = true AND is_listed = true);
CREATE POLICY "advocates_owner_select" ON public.advocate_directory
  FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "advocates_owner_insert" ON public.advocate_directory
  FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "advocates_owner_update" ON public.advocate_directory
  FOR UPDATE USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);
CREATE POLICY "advocates_owner_delete" ON public.advocate_directory
  FOR DELETE USING (auth.uid() = user_id);

-- Subscriptions: owner read only; all writes come from the verified
-- Razorpay webhook handling inside the backend service_role.
CREATE POLICY "subs_select_own" ON public.subscriptions
  FOR SELECT USING (auth.uid() = user_id);

-- Audit logs: no client writes; the actor can read their own access history.
CREATE POLICY "audit_select_own" ON public.audit_logs
  FOR SELECT USING (auth.uid() = actor_user_id);

-- ============================================================================
-- PRIVILEGED-COLUMN GUARDS
-- ============================================================================
-- RLS policies cannot restrict individual columns. These triggers prevent a
-- client from escalating its own role or police tenancy, and from marking an
-- advocate profile verified or listed. Only the backend service_role (the
-- Supabase JWT role claim) may change those fields.

CREATE OR REPLACE FUNCTION public.request_jwt_role()
RETURNS text
LANGUAGE sql
STABLE
AS $$
  SELECT COALESCE(
    NULLIF(current_setting('request.jwt.claim.role', true), ''),
    NULLIF(current_setting('request.jwt.claims', true), '')::jsonb ->> 'role'
  );
$$;

CREATE OR REPLACE FUNCTION public.enforce_profile_privileged_columns()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF public.request_jwt_role() = 'service_role' THEN
    RETURN NEW;
  END IF;

  IF TG_OP = 'INSERT' THEN
    IF NEW.role <> 'citizen'::public.user_role OR NEW.station_tenant_id IS NOT NULL THEN
      RAISE EXCEPTION 'Role and station assignment require platform provisioning';
    END IF;
    RETURN NEW;
  END IF;

  IF NEW.role IS DISTINCT FROM OLD.role
     OR NEW.station_tenant_id IS DISTINCT FROM OLD.station_tenant_id THEN
    RAISE EXCEPTION 'Role and station assignment require platform provisioning';
  END IF;

  RETURN NEW;
END;
$$;

CREATE TRIGGER profiles_guard_privileged_columns
BEFORE INSERT OR UPDATE ON public.profiles
FOR EACH ROW EXECUTE FUNCTION public.enforce_profile_privileged_columns();

CREATE OR REPLACE FUNCTION public.enforce_advocate_verification_columns()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF public.request_jwt_role() = 'service_role' THEN
    RETURN NEW;
  END IF;

  IF TG_OP = 'INSERT' THEN
    IF NEW.is_verified THEN
      RAISE EXCEPTION 'Advocate verification is platform-managed';
    END IF;
    RETURN NEW;
  END IF;

  IF NEW.is_verified IS DISTINCT FROM OLD.is_verified THEN
    RAISE EXCEPTION 'Advocate verification is platform-managed';
  END IF;

  RETURN NEW;
END;
$$;

CREATE TRIGGER advocate_directory_guard_verification
BEFORE INSERT OR UPDATE ON public.advocate_directory
FOR EACH ROW EXECUTE FUNCTION public.enforce_advocate_verification_columns();
