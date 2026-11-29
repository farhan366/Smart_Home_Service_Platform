import { useState } from "react";
import { Link } from "react-router-dom";
import { ChevronRight, Paperclip, ShieldAlert } from "lucide-react";
import api, { errorMessage } from "../api/client";
import usePolling from "../hooks/usePolling";
import { Alert, taka } from "../components/ui";
import AdminTabs from "../components/admin/AdminTabs";
import { DISPUTE_CATEGORY_LABELS, DisputeStatusBadge, PriorityBadge } from "../components/disputes/DisputeStatusBadge";
import { fmtDateTime } from "../utils/format";

export default function AdminDisputes() {
  const [disputes, setDisputes] = useState(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");
  const [error, setError] = useState("");

  usePolling(() => {
    const params = {};
    if (statusFilter) params.status = statusFilter;
    if (categoryFilter) params.category = categoryFilter;
    api.get("/disputes", { params })
      .then(({ data }) => { setDisputes(data); setError(""); })
      .catch((e) => setError(errorMessage(e)));
  }, [statusFilter, categoryFilter], 15000);

  return (
    <main className="mx-auto max-w-6xl space-y-5 px-4 py-8">
      <div>
        <h1 className="text-3xl font-bold">Dispute Resolution Center</h1>
        <p className="text-ink/60">Inspect evidence, track technician responses, and issue refunds or rework orders.</p>
      </div>
      <AdminTabs />
      <Alert>{error}</Alert>

      <div className="panel flex flex-wrap items-end gap-3 !p-4">
        <div>
          <label className="label" htmlFor="sf">Status</label>
          <select id="sf" className="input !w-auto" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All statuses</option>
            <option value="open">Open</option>
            <option value="under_review">Under Review</option>
            <option value="awaiting_info">Awaiting Info</option>
            <option value="resolved_refund">Resolved · Refund</option>
            <option value="resolved_rework">Resolved · Rework</option>
            <option value="rejected">Rejected</option>
          </select>
        </div>
        <div>
          <label className="label" htmlFor="cf">Category</label>
          <select id="cf" className="input !w-auto" value={categoryFilter} onChange={(e) => setCategoryFilter(e.target.value)}>
            <option value="">All categories</option>
            {Object.entries(DISPUTE_CATEGORY_LABELS).map(([k, v]) => (
              <option key={k} value={k}>{v}</option>
            ))}
          </select>
        </div>
      </div>

      {disputes === null ? (
        <p className="py-10 text-center text-ink/60">Loading dispute queue…</p>
      ) : disputes.length === 0 ? (
        <div className="panel py-12 text-center text-ink/60">
          <ShieldAlert className="mx-auto mb-2 text-ink/30" size={28} />
          No disputes match your filter.
        </div>
      ) : (
        <ul className="space-y-3">
          {disputes.map((d) => (
            <li key={d.id}>
              <Link to={`/disputes/${d.id}`} className="panel flex items-center gap-4 transition-colors hover:border-lagoon">
                <div className="min-w-0 flex-1 space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono text-xs font-bold text-lagoon-dark">{d.ticket_code}</span>
                    <DisputeStatusBadge status={d.status} />
                    <PriorityBadge priority={d.priority} />
                    <span className="text-xs text-ink/50">{DISPUTE_CATEGORY_LABELS[d.category] ?? d.category}</span>
                  </div>
                  <h2 className="truncate text-base font-semibold">{d.subject}</h2>
                  <p className="text-xs text-ink/65">
                    Customer: <b>{d.customer_name}</b> vs Technician: <b>{d.provider_name}</b> · Booking #{d.booking_id} ({d.service_area ?? "Dhaka"})
                  </p>
                  <p className="flex items-center gap-3 text-xs text-ink/45">
                    <span>{fmtDateTime(d.created_at)}</span>
                    {d.evidence_count > 0 && <span className="inline-flex items-center gap-1"><Paperclip size={12} /> {d.evidence_count} evidence</span>}
                  </p>
                </div>
                <div className="text-right">
                  {d.disputed_amount != null && <p className="font-bold">{taka(d.disputed_amount)}</p>}
                  {d.refund_amount != null && <p className="text-xs font-semibold text-emerald-700">Refunded {taka(d.refund_amount)}</p>}
                </div>
                <ChevronRight className="text-ink/30" size={18} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
