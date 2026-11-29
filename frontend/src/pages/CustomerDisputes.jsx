import { useState } from "react";
import { Link } from "react-router-dom";
import { ChevronRight, Paperclip, ShieldAlert } from "lucide-react";
import api, { errorMessage } from "../api/client";
import usePolling from "../hooks/usePolling";
import { Alert, taka } from "../components/ui";
import { DISPUTE_CATEGORY_LABELS, DisputeStatusBadge, PriorityBadge } from "../components/disputes/DisputeStatusBadge";
import { fmtDateTime } from "../utils/format";

export default function CustomerDisputes() {
  const [disputes, setDisputes] = useState(null);
  const [error, setError] = useState("");

  usePolling(() => {
    api.get("/disputes")
      .then(({ data }) => { setDisputes(data); setError(""); })
      .catch((e) => setError(errorMessage(e)));
  }, [], 15000);

  return (
    <main className="mx-auto max-w-4xl space-y-5 px-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">My dispute tickets</h1>
          <p className="text-ink/60">Track workmanship, billing, or slot issues and upload supporting evidence.</p>
        </div>
        <Link to="/bookings" className="btn-ghost">View my bookings</Link>
      </div>

      <Alert>{error}</Alert>

      {disputes === null ? (
        <p className="py-10 text-center text-ink/60">Loading dispute tickets…</p>
      ) : disputes.length === 0 ? (
        <div className="panel space-y-2 py-12 text-center">
          <ShieldAlert className="mx-auto text-ink/30" size={32} />
          <p className="font-semibold">No dispute tickets filed</p>
          <p className="text-sm text-ink/60">If you experience an issue with a confirmed or completed booking, open a dispute from its booking detail page.</p>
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
                    {DISPUTE_CATEGORY_LABELS[d.category] ?? d.category} · Booking #{d.booking_id} ({d.service_name}) · Technician: {d.provider_name}
                  </p>
                  <p className="flex items-center gap-3 text-xs text-ink/50">
                    <span>Opened {fmtDateTime(d.created_at)}</span>
                    {d.evidence_count > 0 && (
                      <span className="inline-flex items-center gap-1"><Paperclip size={12} /> {d.evidence_count} file{d.evidence_count > 1 ? "s" : ""}</span>
                    )}
                  </p>
                </div>
                <div className="text-right">
                  {d.refund_amount != null ? (
                    <span className="text-sm font-bold text-emerald-700">Refund {taka(d.refund_amount)}</span>
                  ) : d.disputed_amount != null ? (
                    <span className="text-sm font-bold">{taka(d.disputed_amount)}</span>
                  ) : null}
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
