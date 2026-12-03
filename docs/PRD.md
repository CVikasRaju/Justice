# Product Requirements Document (PRD) — NyayaSetu AI

## 1. Product Vision & Legal Positioning

NyayaSetu AI is an **AI-powered Indian legal information, research, compliance, and document-drafting platform** serving three stakeholders operating on the same statutory framework: **Citizens**, **Advocates (and Law Students)**, and **Police / Investigating Officers**.

### Mandatory Regulatory Positioning
* **Not Unauthorized Practice of Law:** Under the Advocates Act, 1961, software cannot practise law or substitute for a licensed advocate. Every AI output must be clearly labelled as **Legal Information & Drafting Assistance** with a persistent disclaimer advising review by a qualified advocate before court filing.
* **Bar Council of India (BCI) Rule 36 Compliance:** Advocates are prohibited from advertising, soliciting clients, or paying referral commissions.
  * The **Advocate Directory** MUST operate strictly as a neutral, user-initiated lookup directory.
  * Allowed profile fields ONLY (per the Rule 36 Schedule): Full Name, Bar Council Enrolment Number, State Bar Council Name, Year of Enrolment, Office Address/City, Contact Info, Academic/Professional Qualifications, and Neutral Areas of Practice.
  * **STRICTLY PROHIBITED:** Star ratings, client reviews/testimonials, "Top Lawyer" badges, paid profile boosts, featured listings, "Hire Now / Call Now" promotional banners, or per-lead referral fees.
  * Mandatory entry acknowledgement modal on the directory stating the user is seeking information of their own accord with zero solicitation.

---

## 2. User Roles & Core Workflows

### 2.1 Citizen Workspace (B2C)
* **Plain-Language Incident Intake:** Guided questionnaire (voice or text in English, Hindi, Kannada — extensible to 8th Schedule languages) capturing state/jurisdiction, date of incident, police/court status, and parties involved.
* **Constitutional Rights & Statutory Decoder:** Identifies applicable Constitutional Articles (e.g., Articles 14, 19, 21, 22, 32, 226) alongside everyday statutory protections and liabilities.
* **FIR / Legal Notice OCR Analyzer:** Citizen uploads a photo or PDF of an FIR, summons, or legal notice. The app extracts text, strips PII before LLM reasoning, translates legal jargon into plain language, explains every charge (bailable vs. non-bailable, cognizable vs. non-cognizable, maximum punishment), and lists immediate do's & don'ts.
* **Opponent Violation Finder & Complaint Builder:** Analyses what legal mistakes the opposing party committed, maps exact applicable sections (BNS / Consumer Protection Act / IT Act / NI Act), and generates a structured draft police complaint, cybercrime report summary, or formal grievance letter.
* **Neutral Advocate Directory:** Filter verified advocates by City/District, Court Level, Language Spoken, and Practice Area (strictly non-discriminatory objective filters; zero demographic filters).

### 2.2 Advocate / Lawyer & Law Student Workspace (B2B)
* **Bi-Directional Statutory Mapper:** Instant lookup and side-by-side comparison between repealed codes and new codes: **IPC ↔ BNS**, **CrPC ↔ BNSS**, and **Indian Evidence Act ↔ BSA**, highlighting changes in punishments, definitions, and procedural timelines.
* **Case Strategy & Counter-Argument Engine:** Given case facts or an uploaded FIR/charge sheet, generates:
  * Supporting & opposing Articles/Amendments/Sections
  * Essential legal ingredients required to prove or disprove each charge
  * Defence/prosecution strategy matrix with counter-arguments
  * Writ maintainability checker (High Court Article 226 vs. Supreme Court Article 32; alternative remedy analysis)
* **Procedural Lapse Detector:** Scans uploaded FIRs, arrest memos, and charge sheets to flag statutory violations by investigating agencies (e.g., missing mandatory BNSS Section 105 search/seizure audio-video recording, Section 35 arrest notice lapses, or Section 173 timeline violations).
* **Court-Ready Drafting Co-Pilot:** Generates structured Indian court drafts (Anticipatory/Regular Bail applications, Section 138 NI Act demand notices, Legal Notice replies, Consumer Complaints, Writ Petition outlines) with strictly verified citations linked directly to bare-act text.
* **Verified Advocate Listing:** Advocates with verified State Bar Council Enrolment Numbers can opt into the neutral directory at no extra lead fee.

### 2.3 Police / Investigating Officer (IO) Workspace (B2G)
* **Incident-to-BNS Section Recommender:** Officer inputs incident summary; system recommends exact BNS/special-act sections with rationale, cognizability, bailability, and triable court level.
* **Mandatory BNSS Compliance Checklist:** Dynamic, case-specific checklist triggered by case stage (FIR Registration, Arrest, Search & Seizure, Forensic Mandates for offences punishable ≥ 7 years under BNSS Section 176(3), Zero FIR under Section 173, Remand, Charge Sheet filing).
* **Charge-Sheet Readiness Validator:** Audits draft investigation notes against BNSS/BSA admissibility rules (e.g., BSA Section 63 electronic evidence hash/certificate requirements) to prevent avoidable acquittals.
* **Isolated Deployment Readiness:** Designed with tenant isolation and pluggable LLM provider endpoints so state police departments can deploy on sovereign/NIC/isolated VPC infrastructure without exposing real case data to consumer clouds.

---

## 3. Modular Law Packs Roadmap

To maintain >98% retrieval precision and zero section mix-ups, legal data is ingested in versioned, modular **Law Packs**:

* **Phase 1 (MVP Core — Uniform Central Laws):**
  1. The Constitution of India (All Articles, Schedules, and Amendments)
  2. Bharatiya Nyaya Sanhita (BNS), 2023 + IPC 1860 Cross-Reference Table
  3. Bharatiya Nagarik Suraksha Sanhita (BNSS), 2023 + CrPC 1973 Cross-Reference Table
  4. Bharatiya Sakshya Adhiniyam (BSA), 2023 + Indian Evidence Act 1872 Cross-Reference Table
* **Phase 2 (High-Volume Civil & Quasi-Criminal Central Laws):**
  5. Information Technology Act, 2000 (Cybercrime & electronic offences)
  6. Consumer Protection Act, 2019
  7. Negotiable Instruments Act, 1881 (Section 138 Cheque Bounce focus)
* **Phase 3 (State-Specific Property & Tenancy Packs):**
  8. State modular packs starting with Karnataka (Karnataka Land Revenue Act, Karnataka Rent Act, RERA Karnataka), followed by Maharashtra, Delhi, and Tamil Nadu.

---

## 4. Monetization & Feature-Gating Matrix (INR / Razorpay)

All entitlement checks MUST be enforced **server-side** (FastAPI + Supabase PostgreSQL), never purely in frontend UI.

| Tier | Target User | Pricing (INR) | Included Access | Locked / Paid Features |
| :--- | :--- | :--- | :--- | :--- |
| **Citizen Free** | Citizens | ₹0 | 3 basic legal Q&A queries/day; plain-language Article/BNS section lookup; Constitutional Rights guide; Browse Neutral Advocate Directory. | FIR/Notice OCR upload & decoding; Opponent violation audit; Full action roadmap; Downloadable complaint drafts. |
| **Citizen Case Pack** | Citizens (Urgent Need) | **₹199 one-time** (per case, 30-day access) | Unlocks full OCR decoding, charge breakdown, violation audit, action roadmap, and up to 5 complaint/notice drafts for 1 active case. | Multi-case workspace; Unlimited monthly queries. |
| **Citizen Plus** | Citizens | **₹199 / month** | Unlimited queries, up to 5 active cases/month, full OCR + drafting + multilingual audio output. | Advocate court-drafting templates & precedent research. |
| **Law Student** | Verified Students | **₹199 / month** | Full IPC↔BNS mapper, Constitution & case strategy breakdowns, limited drafting (10/mo). | Advocate Directory listing; High-volume OCR batch uploads. |
| **Advocate Pro** | Practising Lawyers | **₹699 / month** *(or ₹6,999/yr)* | Unlimited strategy & counter-arguments, procedural lapse detector, unlimited OCR analysis, court-ready pleading drafts, verified BCI-compliant directory profile. | Police IO compliance module. |
| **Police Institutional** | Police Stations / Districts (B2G via GeM) | **₹25,000 / year** per station *(custom district tiers)* | Multi-officer RBAC seats, BNS section selector, mandatory BNSS/BSA checklists, charge-sheet validator, isolated data retention & audit exports. | Managed via institutional billing / admin provisioning. |

---

## 5. Non-Functional Requirements

* **Zero Unverified Legal Citations:** 100% of cited Articles, Sections, and Amendments MUST pass automated database verification against `statute_chunks`. If a citation cannot be verified, it is stripped/flagged before response delivery.
* **Latency:** Hybrid RAG search < 300 ms; first streamed token < 1.5 s; OCR + full FIR decode < 12 s.
* **Privacy:** Full compliance with India's Digital Personal Data Protection (DPDP) Act, 2023 and DPDP Rules, 2025 (versioned consent, PII masking before LLM calls, 1-year tamper-evident audit logs, 1-click cascading erasure).
* **API-First Design:** All backend endpoints expose clean versioned REST JSON (`/api/v1/...`) so a Flutter mobile app can connect seamlessly alongside the Next.js web app without duplicating business logic.
