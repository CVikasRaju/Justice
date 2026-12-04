-- ============================================================================
-- NyayaSetu AI — Audit-log append-only guard
-- ============================================================================
-- Layer 2 requires tamper-evident, append-only audit records. RLS blocks
-- client writes, and this trigger blocks accidental or malicious backend
-- UPDATE/DELETE calls too. The sole permitted mutation is nulling the actor
-- during DPDP erasure; every other column must be byte-for-byte unchanged.
-- ============================================================================

CREATE OR REPLACE FUNCTION public.enforce_audit_logs_append_only()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
  IF TG_OP = 'DELETE' THEN
    RAISE EXCEPTION 'audit_logs are append-only; rows cannot be deleted';
  END IF;

  IF OLD.actor_user_id IS NOT NULL
     AND NEW.actor_user_id IS NULL
     AND NEW.action = OLD.action
     AND NEW.resource_type = OLD.resource_type
     AND NEW.resource_id IS NOT DISTINCT FROM OLD.resource_id
     AND NEW.ip_hash IS NOT DISTINCT FROM OLD.ip_hash
     AND NEW.metadata = OLD.metadata
     AND NEW.created_at = OLD.created_at
  THEN
    RETURN NEW;
  END IF;

  RAISE EXCEPTION 'audit_logs are append-only; only actor anonymization is permitted';
END;
$$;

CREATE TRIGGER audit_logs_append_only
BEFORE UPDATE OR DELETE ON public.audit_logs
FOR EACH ROW EXECUTE FUNCTION public.enforce_audit_logs_append_only();
