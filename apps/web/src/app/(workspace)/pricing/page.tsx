import { InvoiceHistory } from "@/components/invoice-history";
import { LegalDisclaimer } from "@/components/legal-disclaimer";
import { PricingPlans } from "@/components/pricing-plans";
import { parseInvoices } from "@/lib/api/rows";
import { createSupabaseServerClient } from "@/lib/supabase/server";

export const dynamic = "force-dynamic";

interface PricingPageProps {
  searchParams: Promise<{ case_id?: string | string[] }>;
}

export default async function PricingPage({ searchParams }: PricingPageProps) {
  const supabase = await createSupabaseServerClient();
  const {
    data: { user },
  } = await supabase.auth.getUser();

  if (!user) {
    return null;
  }

  const params = await searchParams;
  const caseId = typeof params.case_id === "string" ? params.case_id : null;

  const { data: subscription } = await supabase
    .from("subscriptions")
    .select("tier, status, current_period_end")
    .eq("user_id", user.id)
    .order("created_at", { ascending: false })
    .limit(1)
    .maybeSingle();

  const { data: invoices } = await supabase
    .from("billing_invoices")
    .select(
      "id, plan_code, description, amount_paise, currency, status, paid_at",
    )
    .eq("user_id", user.id)
    .order("paid_at", { ascending: false });

  const subscriptionActive = subscription?.status === "active";
  const currentTier =
    subscriptionActive && subscription ? String(subscription.tier) : "free";

  return (
    <div className="space-y-6">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Plans &amp; billing
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Choose a plan in INR, pay through Razorpay with UPI or a card, and see
          every invoice here. All features stay server-enforced.
        </p>
      </header>

      <LegalDisclaimer compact />

      <PricingPlans currentTier={currentTier} caseId={caseId} />

      <InvoiceHistory invoices={parseInvoices(invoices)} />
    </div>
  );
}
