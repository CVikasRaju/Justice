const roleCards = [
  {
    title: "Citizens",
    summary:
      "Understand your Constitutional rights in plain language, decode an FIR or legal notice, and prepare a structured complaint.",
    items: [
      "Constitutional rights decoder",
      "FIR and notice OCR analysis",
      "Complaint and grievance drafting",
    ],
  },
  {
    title: "Advocates and Law Students",
    summary:
      "Map repealed codes to the new criminal laws, build case strategy, and draft court-ready pleadings with verified citations.",
    items: [
      "IPC to BNS and CrPC to BNSS mapper",
      "Case strategy and counter-arguments",
      "Procedural lapse detector",
    ],
  },
  {
    title: "Police and Investigating Officers",
    summary:
      "Translate an incident into the correct BNS sections and work through mandatory BNSS and BSA compliance steps.",
    items: [
      "Incident-to-BNS section recommender",
      "BNSS compliance checklists",
      "Charge-sheet readiness validator",
    ],
  },
];

const principles = [
  {
    title: "Zero unverified citations",
    body: "Every cited Article and Section is checked against the stored bare-Act corpus before it reaches you. Unmatched citations are flagged, never displayed as verified.",
  },
  {
    title: "Privacy by design",
    body: "Document text is stripped of Aadhaar, PAN, phone, email and address identifiers before any external model call, in line with the DPDP Act, 2023.",
  },
  {
    title: "Neutral advocate directory",
    body: "A user-initiated lookup of verified advocates. No ratings, reviews, paid boosts or promotional call-to-action, consistent with BCI Rule 36.",
  },
];

const steps = [
  {
    title: "Structured intake",
    body: "A guided questionnaire captures the jurisdiction, timeline and procedural facts that change the legal answer.",
  },
  {
    title: "Hybrid statutory retrieval",
    body: "Exact Section matching and dense vector search are merged, so a query for an old IPC provision also surfaces the active BNS provision.",
  },
  {
    title: "Deterministic verification",
    body: "The model explains; the database verifies. Only citations found in the bare-Act corpus are presented as verified, with the official text attached.",
  },
];

export default function HomePage() {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-6xl flex-col px-5 pb-16 pt-8 sm:px-8">
      <header className="flex flex-col gap-6 border-b border-slate-200 pb-6 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-center gap-3">
          <span
            aria-hidden="true"
            className="flex h-10 w-10 items-center justify-center rounded-xl bg-slate-900 text-lg font-semibold text-amber-300"
          >
            NS
          </span>
          <div>
            <p className="text-lg font-semibold tracking-tight">NyayaSetu AI</p>
            <p className="text-xs text-slate-500">
              Indian legal information and drafting assistance
            </p>
          </div>
        </div>
        <nav aria-label="Primary" className="flex flex-wrap gap-4 text-sm font-medium text-slate-600">
          <a className="hover:text-slate-900" href="#workspaces">
            Workspaces
          </a>
          <a className="hover:text-slate-900" href="/directory">
            Advocate directory
          </a>
          <a
            className="rounded-lg bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-700"
            href="/auth/sign-in"
          >
            Sign in
          </a>
        </nav>
      </header>

      <section className="grid gap-10 py-14 lg:grid-cols-[1.15fr_0.85fr] lg:items-center">
        <div className="space-y-6">
          <p className="inline-flex items-center rounded-full border border-amber-300 bg-amber-50 px-3 py-1 text-xs font-semibold uppercase tracking-wide text-amber-800">
            Legal information, not legal advice
          </p>
          <h1 className="text-4xl font-semibold leading-tight tracking-tight text-slate-900 sm:text-5xl">
            Verified Indian law, translated into the next step.
          </h1>
          <p className="max-w-2xl text-lg leading-relaxed text-slate-600">
            One statutory knowledge base for citizens, advocates and investigating
            officers — grounded in the Constitution, the BNS, the BNSS and the BSA,
            not in model memory.
          </p>
          <div className="flex flex-wrap gap-3">
            <a
              href="/auth/sign-in"
              className="rounded-lg bg-slate-900 px-5 py-3 text-sm font-semibold text-white transition hover:bg-slate-700"
            >
              Open your workspace
            </a>
            <a
              href="#disclaimer"
              className="rounded-lg border border-slate-300 px-5 py-3 text-sm font-semibold text-slate-800 transition hover:border-slate-400"
            >
              Read the disclaimer
            </a>
          </div>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
          <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Grounded in
          </p>
          <ul className="mt-4 space-y-3 text-sm text-slate-700">
            <li className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
              <span>The Constitution of India</span>
              <span className="text-xs text-slate-500">Articles 14, 19, 20, 21, 22, 32, 226</span>
            </li>
            <li className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
              <span>Bharatiya Nyaya Sanhita, 2023</span>
              <span className="text-xs text-slate-500">with IPC cross-walk</span>
            </li>
            <li className="flex items-center justify-between gap-4 border-b border-slate-100 pb-3">
              <span>Bharatiya Nagarik Suraksha Sanhita, 2023</span>
              <span className="text-xs text-slate-500">with CrPC cross-walk</span>
            </li>
            <li className="flex items-center justify-between gap-4">
              <span>Bharatiya Sakshya Adhiniyam, 2023</span>
              <span className="text-xs text-slate-500">with Evidence Act cross-walk</span>
            </li>
          </ul>
        </div>
      </section>

      <section id="workspaces" className="scroll-mt-24 py-10">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-semibold tracking-tight text-slate-900">
            Three workspaces, one verified corpus
          </h2>
          <p className="mt-3 text-slate-600">
            Each workspace is tailored to its role, but every answer draws on the same
            stored statutory text and the same citation verifier.
          </p>
        </div>
        <div className="mt-8 grid gap-5 md:grid-cols-3">
          {roleCards.map((role) => (
            <article
              key={role.title}
              className="flex h-full flex-col rounded-2xl border border-slate-200 bg-white p-6 shadow-sm"
            >
              <h3 className="text-lg font-semibold text-slate-900">{role.title}</h3>
              <p className="mt-3 flex-1 text-sm leading-relaxed text-slate-600">
                {role.summary}
              </p>
              <ul className="mt-5 space-y-2 border-t border-slate-100 pt-4 text-sm text-slate-700">
                {role.items.map((item) => (
                  <li key={item} className="flex gap-2">
                    <span aria-hidden="true" className="mt-0.5 text-amber-600">
                      •
                    </span>
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </article>
          ))}
        </div>
      </section>

      <section id="how-it-works" className="scroll-mt-24 py-10">
        <h2 className="text-2xl font-semibold tracking-tight text-slate-900">How it works</h2>
        <div className="mt-8 grid gap-5 md:grid-cols-3">
          {steps.map((step, index) => (
            <article key={step.title} className="rounded-2xl border border-slate-200 bg-white p-6">
              <p className="text-xs font-semibold uppercase tracking-wide text-amber-700">
                Step {index + 1}
              </p>
              <h3 className="mt-2 text-lg font-semibold text-slate-900">{step.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{step.body}</p>
            </article>
          ))}
        </div>
      </section>

      <section className="py-10">
        <h2 className="text-2xl font-semibold tracking-tight text-slate-900">Founding principles</h2>
        <div className="mt-8 grid gap-5 md:grid-cols-3">
          {principles.map((principle) => (
            <article
              key={principle.title}
              className="rounded-2xl border border-slate-200 bg-white p-6"
            >
              <h3 className="text-base font-semibold text-slate-900">{principle.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-600">{principle.body}</p>
            </article>
          ))}
        </div>
      </section>

      <section
        id="disclaimer"
        className="mt-auto scroll-mt-24 rounded-2xl border border-amber-300 bg-amber-50 p-6"
        aria-labelledby="disclaimer-heading"
      >
        <h2 id="disclaimer-heading" className="text-base font-semibold text-amber-950">
          Legal information, not legal advice
        </h2>
        <p className="mt-2 text-sm leading-relaxed text-amber-900">
          NyayaSetu AI provides legal information and drafting assistance. It is not a law
          firm, does not practise law, and does not replace a qualified advocate. Every
          citation and draft must be verified against the official bare Act and reviewed by
          an advocate before being relied on or filed in any court or authority.
        </p>
      </section>

      <footer className="mt-10 flex flex-col gap-2 border-t border-slate-200 pt-6 text-xs text-slate-500 sm:flex-row sm:items-center sm:justify-between">
        <p>© 2026 NyayaSetu AI. Built for India.</p>
        <p>DPDP Act, 2023 aligned · BCI Rule 36 compliant directory.</p>
      </footer>
    </main>
  );
}
