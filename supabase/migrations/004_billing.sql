-- ============================================================================
-- NyayaSetu AI — Razorpay billing ledger, idempotency and GST invoices
-- ============================================================================
-- Entitlements are unlocked ONLY after the backend verifies the HMAC-SHA256
-- webhook signature. Every accepted event is written once here, keyed by the
-- Razorpay event id, so a retried delivery cannot double-unlock or double-charge.
--
-- Invoice rows are retained for GST/tax law after a DPDP erasure, so they are
-- deliberately NOT cascaded with the profile: erasure nulls `user_id` and keeps
-- only the anonymized billing facts. Clients may read their own invoices and can
-- never insert, update or delete them; only the backend service role can.
-- ============================================================================

CREATE TABLE IF NOT EXISTS public.billing_events (
  id BIGSERIAL PRIMARY KEY,
  razorpay_event_id TEXT NOT NULL UNIQUE,
  event_type TEXT NOT NULL,
  payload JSONB NOT NULL DEFAULT '{}'::jsonb,
  processed BOOLEAN NOT NULL DEFAULT FALSE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS public.billing_invoices (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID REFERENCES public.profiles(id) ON DELETE SET NULL,
  razorpay_payment_id TEXT UNIQUE,
  plan_code TEXT NOT NULL,
  description TEXT NOT NULL,
  amount_paise INTEGER NOT NULL CHECK (amount_paise >= 0),
  currency TEXT NOT NULL DEFAULT 'INR',
  status TEXT NOT NULL DEFAULT 'paid',
  paid_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
  created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_billing_invoices_user
  ON public.billing_invoices (user_id, paid_at DESC);

ALTER TABLE public.billing_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.billing_invoices ENABLE ROW LEVEL SECURITY;

-- No client can read the webhook ledger; the service role bypasses RLS.
CREATE POLICY "billing_events_no_client_access" ON public.billing_events
  FOR SELECT USING (false);

-- Owners can read their invoice history; no client write policy exists.
CREATE POLICY "billing_invoices_select_own" ON public.billing_invoices
  FOR SELECT USING (auth.uid() = user_id);
