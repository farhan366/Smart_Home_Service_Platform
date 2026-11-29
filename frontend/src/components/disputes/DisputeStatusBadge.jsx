const DISPUTE_STYLES = {
  open: ["Open", "bg-amber-50 text-amber-800 border-amber-200"],
  under_review: ["Under Review", "bg-sky-50 text-sky-800 border-sky-200"],
  awaiting_info: ["Awaiting Info", "bg-violet-50 text-violet-800 border-violet-200"],
  resolved_refund: ["Resolved · Refund", "bg-emerald-50 text-emerald-800 border-emerald-200"],
  resolved_rework: ["Resolved · Rework", "bg-emerald-50 text-emerald-800 border-emerald-200"],
  rejected: ["Rejected", "bg-red-50 text-danger border-danger/30"],
};

export const DISPUTE_CATEGORY_LABELS = {
  workmanship: "Sub-standard Workmanship",
  billing: "Billing Discrepancy",
  unfulfilled_slot: "Unfulfilled Slot / No-Show",
  behavior: "Unprofessional Behavior",
  other: "Other Issue",
};

const PRIORITY_STYLES = {
  low: "bg-slate-100 text-slate-600",
  medium: "bg-sky-50 text-sky-700",
  high: "bg-orange-50 text-orange-800",
  urgent: "bg-red-50 text-danger",
};

export function DisputeStatusBadge({ status }) {
  const [label, cls] = DISPUTE_STYLES[status] ?? [status, "bg-white text-ink border-line"];
  return <span className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-semibold ${cls}`}>{label}</span>;
}

export function PriorityBadge({ priority }) {
  return (
    <span className={`inline-flex items-center rounded-md px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide ${PRIORITY_STYLES[priority] ?? "bg-paper text-ink"}`}>
      {priority}
    </span>
  );
}
