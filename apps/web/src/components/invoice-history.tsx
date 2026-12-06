import { formatInr } from "@/lib/billing/plans";
import type { BillingInvoice } from "@/lib/api/types";

interface InvoiceHistoryProps {
  invoices: readonly BillingInvoice[];
}

export function InvoiceHistory({ invoices }: InvoiceHistoryProps) {
  return (
    <section
      aria-labelledby="invoices-heading"
      className="rounded-2xl border border-slate-200 bg-white p-5"
    >
      <h2 id="invoices-heading" className="text-lg font-semibold text-slate-900">
        Invoice history
      </h2>
      <p className="mt-1 text-sm text-slate-600">
        GST invoices for Razorpay payments. After an account erasure only these
        anonymized billing facts are retained, as tax law requires.
      </p>

      {invoices.length === 0 ? (
        <p className="mt-3 text-sm text-slate-600">
          No payment has been recorded yet.
        </p>
      ) : (
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="py-2 pr-4">Date</th>
                <th className="py-2 pr-4">Description</th>
                <th className="py-2 pr-4">Amount</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-slate-700">
              {invoices.map((invoice) => (
                <tr key={invoice.id}>
                  <td className="py-2 pr-4">
                    {new Date(invoice.paid_at).toLocaleDateString("en-IN")}
                  </td>
                  <td className="py-2 pr-4">{invoice.description}</td>
                  <td className="py-2 pr-4">
                    {formatInr(invoice.amount_paise)}
                  </td>
                  <td className="py-2 capitalize">{invoice.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}
