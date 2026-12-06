# Personal Data Breach Response Runbook — NyayaSetu AI

> **Regulatory Basis:** Digital Personal Data Protection (DPDP) Act, 2023 (Section 8(6)) and DPDP Rules, 2025 (Rules 6 & 7) require notifying the **Data Protection Board of India (DPB)** and affected **Data Principals** without delay and within **72 hours** of becoming aware of a personal data breach. Separately, the **CERT-In Directions (28 April 2022)** under Section 70B of the Information Technology Act, 1961 require reporting of specified cyber incidents to **CERT-In within 6 hours** of detection. The shorter **6-hour clock** governs the first report; the DPDP 72-hour workflow runs in parallel.

---

## 1. Detection & Triage (Hour 0 – Hour 2)

### Triggers
- Unusual spikes in `AUTH_FAIL`, `DOC_UPLOAD`, or `PII_ERASURE` events in `public.audit_logs`.
- Unexpected access or error alerts on Supabase Storage (`case-documents`), PostgreSQL, or FastAPI (`services/ai-engine`).
- Discovery of a leaked credential in git history, CI logs, or dependency alerts (`scripts/scan_secrets.py`).
- Any suspected unauthorized read of raw unredacted files, `SUPABASE_SERVICE_ROLE_KEY`, or `DATABASE_URL`.

### Immediate Actions
1. Assign an Incident Commander and open an internal incident log (do **not** store raw user PII inside incident tickets).
2. Capture immutable evidence: snapshot `audit_logs` window, FastAPI access logs (IP hashes, request IDs), and Supabase Auth logs.
3. Verify whether `pii_redactor.py` stripped identifiers prior to any affected LLM payload or `case_documents.extracted_text_redacted` row.
4. Record **T0 = the moment of detection** in the incident log. The CERT-In 6-hour clock and the DPDP 72-hour clock both start from T0.

---

## 2. Containment & Token / Key Revocation (Hour 2 – Hour 6)

1. **Revoke Compromised Credentials Immediately:**
   - Rotate `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_SECRET` (or JWKS signing keys), `DATABASE_URL` password, `RAZORPAY_KEY_SECRET`, `RAZORPAY_WEBHOOK_SECRET`, and `LLM_API_KEY`.
   - Update secrets in Vercel (frontend BFF) and FastAPI host (Render/Railway/Fly.io), then trigger rolling restarts.
2. **Revoke Active User Sessions:**
   - In Supabase Auth Admin API / Dashboard, invalidate active refresh tokens and force re-authentication for all potentially impacted accounts.
3. **Isolate Storage / Endpoints:**
   - If a storage path or signed URL was exposed, disable external access to `case-documents` bucket temporarily and verify RLS policies via `python scripts/check_rls.py` and `node scripts/verify_schema.mjs`.
   - Inspect `billing_events` and `subscriptions` for unauthorized entitlement changes.
4. **File the CERT-In report before T0 + 6 hours:** use the CERT-In incident reporting channel with the incident type, detection time, affected systems, indicators and the Grievance Officer contact. File a preliminary report even if the investigation is incomplete and submit updates as facts are confirmed. Never attach raw personal data to the report.

---

## 3. Impact Assessment (Hour 6 – Hour 24)

Determine and document:
- **Scope:** Number and category of affected Data Principals (`citizen`, `advocate`, `student`, `police_io`).
- **Data Classes Exposed:** Account metadata (`profiles`), redacted case texts (`case_documents.extracted_text_redacted`), original uploaded documents in `case-documents`, or payment metadata (`billing_invoices`).
- **Root Cause:** Vulnerability class (credential leak, misconfiguration, BFF/RLS bypass, third-party compromise) and remediation patch verified by automated tests.

---

## 4. Mandatory Notifications — CERT-In 6 Hours, DPDP 72 Hours

### A. CERT-In Report (Within 6 Hours of Detection)
Submit through the CERT-In incident reporting channel:
1. Incident type and T0 detection timestamp (with timezone).
2. Affected systems and services (Supabase Auth/Storage/Postgres, FastAPI, Next.js BFF).
3. Initial indicators and observed impact, marked preliminary if unconfirmed.
4. Containment actions already taken (key rotation, session revocation, endpoint isolation).
5. Grievance Officer / incident contact details.

Do not include raw personal data, credentials or full request logs in the CERT-In submission. CERT-In may request additional logs; supply them through an agreed secure channel and retain them in India.

### B. Initial Intimation to the Data Protection Board of India (Within 72 Hours)
Submit via the DPB electronic portal with:
1. Description of the breach (nature, date/time of occurrence and detection, affected systems).
2. Likely impact and categories/approximate count of affected Data Principals and records.
3. Containment, mitigation, and remedial measures already taken and planned.
4. Contact details of the Grievance Officer / Data Protection contact for follow-up.

### C. Direct Notice to Affected Data Principals (Without Delay / Within 72 Hours)
Send a plain-language notice (in English and user's `preferred_language` where feasible) covering:
1. Description of the breach and the specific personal data involved.
2. Likely consequences and risks (e.g., phishing or unauthorized case access).
3. Steps taken by NyayaSetu AI to mitigate harm (token revocation, key rotation, RLS verification).
4. Recommended protective actions for the user (rotate password, review `Privacy Center` consent history, trigger export/erasure if desired).
5. Grievance Officer contact details.

---

## 5. Post-Incident Hardening & Verification

1. Add a regression test to `services/ai-engine/tests/test_security_penetration.py` or `test_dpdp_privacy.py` covering the exact root cause.
2. Run all 6 verification layers in `docs/VERIFICATION_AND_AUDIT.md`.
3. Retain security logs and incident records for at least **180 days within India** per the CERT-In Directions, and breach logs and remediation records alongside `audit_logs` for at least **365 days** per DPDP Rule 6.
