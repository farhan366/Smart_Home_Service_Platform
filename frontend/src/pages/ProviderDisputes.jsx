import { useState } from "react";
import { Link } from "react-router-dom";
import { ChevronRight, Paperclip, ShieldAlert } from "lucide-react";
import api, { errorMessage } from "../api/client";
import usePolling from "../hooks/usePolling";
import { Alert, taka } from "../components/ui";
import ProviderTabs from "../components/booking/ProviderTabs";
import { DISPUTE_CATEGORY_LABELS, DisputeStatusBadge, PriorityBadge } from "../components/disputes/DisputeStatusBadge";
import { fmtDateTime } from "../utils/format";

export default function ProviderDisputes() {
  const [disputes, setDisputes] = useState(null);
  const [error, setError] = useState("");

  usePolling(() => {
    api.get("/disputes")
      .then(({ data }) => { setDisputes(data); setError(""); })
      .catch((e) => setError(errorMessage(e)));
  }, [], 15000);

  return (
    <main className="mx-auto max-w-4xl space-y-5 px-4 py-8">
      <div>
        <h1 className="text-3xl font-bold">Disputes &amp; quality tickets</h1>
        <p className="text-ink/60">Review customer complaints, submit your response, and attach proof of completed work.</p>
      </div>
      <ProviderTabs />
      <Alert>{error}</Alert>

      {disputes === null ? (
        <p className="py-10 text-center text-ink/60">Loading disputes…</p>
      ) : disputes.length === 0 ? (
        <div className="panel space-y-2 py-12 text-center">
          <ShieldAlert className="mx-auto text-emerald-500/60" size={32} />
          <p className="font-semibold">Clean record — no disputes against your jobs.</p>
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
                  </div>
                  <h2 className="truncate text-base font-semibold">{d.subject}</h2>
                  <p className="text-xs text-ink/60">
                    {DISPUTE_CATEGORY_LABELS[d.category] ?? d.category} · Customer: {d.customer_name} · Booking #{d.booking_id}
                  </p>
                  <p className="flex items-center gap-3 text-xs text-ink/50">
                    <span>{fmtDateTime(d.created_at)}</span>
                    {d.evidence_count > 0 && <span className="inline-flex items-center gap-1"><Paperclip size={12} /> {d.evidence_count} file{d.evidence_count > 1 ? "s" : ""}</span>}
                  </p>
                </div>
                {d.disputed_amount != null && <span className="text-sm font-bold">{taka(d.disputed_amount)}</span>}
                <ChevronRight className="text-ink/30" size={18} />
              </Link>
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
