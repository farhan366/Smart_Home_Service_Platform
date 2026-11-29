import { useState } from "react";
import { ShieldAlert, Upload, X } from "lucide-react";
import api, { errorMessage } from "../../api/client";
import { Alert } from "../ui";
import { DISPUTE_CATEGORY_LABELS } from "./DisputeStatusBadge";

export default function OpenDisputeModal({ booking, onClose, onCreated }) {
  const [category, setCategory] = useState("workmanship");
  const [priority, setPriority] = useState("medium");
  const [subject, setSubject] = useState("");
  const [description, setDescription] = useState("");
  const [disputedAmount, setDisputedAmount] = useState(
    booking.final_amount ?? booking.quoted_amount ?? ""
  );
  const [file, setFile] = useState(null);
  const [caption, setCaption] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data: ticket } = await api.post("/disputes", {
        booking_id: booking.id,
        category,
        priority,
        subject: subject.trim(),
        description: description.trim(),
        disputed_amount: disputedAmount === "" ? null : Number(disputedAmount),
      });
      if (file) {
        const fd = new FormData();
        fd.append("file", file);
        if (caption.trim()) fd.append("caption", caption.trim());
        await api.post(`/disputes/${ticket.id}/evidence`, fd, {
          headers: { "Content-Type": "multipart/form-data" },
        }).catch(() => {});
      }
      onCreated?.(ticket);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink/50 p-4 backdrop-blur-xs">
      <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-line bg-white p-6 shadow-xl space-y-4">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h2 className="flex items-center gap-2 text-xl font-bold text-ink">
              <ShieldAlert size={20} className="text-danger" /> Report an issue
            </h2>
            <p className="text-xs text-ink/60">
              Booking #{booking.id} · {booking.category?.name ?? "Home service"} with {booking.provider?.full_name}
            </p>
          </div>
          <button type="button" onClick={onClose} className="text-ink/40 hover:text-ink"><X size={18} /></button>
        </div>

        <Alert>{error}</Alert>

        <form onSubmit={submit} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="d-cat">Issue Category</label>
              <select id="d-cat" className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
                {Object.entries(DISPUTE_CATEGORY_LABELS).map(([k, v]) => (
                  <option key={k} value={k}>{v}</option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="d-pri">Priority</label>
              <select id="d-pri" className="input" value={priority} onChange={(e) => setPriority(e.target.value)}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
            </div>
          </div>

          <div>
            <label className="label" htmlFor="d-sub">Subject</label>
            <input
              id="d-sub"
              className="input"
              required
              minLength={5}
              maxLength={160}
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="e.g. Water still leaking after AC servicing"
            />
          </div>

          <div>
            <label className="label" htmlFor="d-desc">Detailed description</label>
            <textarea
              id="d-desc"
              className="input"
              rows={4}
              required
              minLength={15}
              maxLength={3000}
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="Describe what happened, billing discrepancies, or unfinished work..."
            />
          </div>

          <div>
            <label className="label" htmlFor="d-amt">Disputed amount (৳, optional)</label>
            <input
              id="d-amt"
              type="number"
              min="0"
              step="1"
              className="input"
              value={disputedAmount}
              onChange={(e) => setDisputedAmount(e.target.value)}
            />
          </div>

          <div className="rounded-xl border border-dashed border-line bg-paper/60 p-3.5 space-y-2">
            <label className="label flex items-center gap-1.5" htmlFor="d-file">
              <Upload size={14} className="text-lagoon" /> Attach photo or receipt evidence (JPG, PNG, WEBP, PDF · max 5MB)
            </label>
            <input
              id="d-file"
              type="file"
              accept="image/jpeg,image/png,image/webp,application/pdf"
              className="block w-full text-xs text-ink/70"
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
            {file && (
              <input
                className="input !py-1.5 text-xs"
                placeholder="Short caption for this evidence (optional)"
                value={caption}
                onChange={(e) => setCaption(e.target.value)}
              />
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-ghost" onClick={onClose}>Cancel</button>
            <button className="btn-danger !bg-danger !text-white hover:!bg-red-800" disabled={busy}>
              <ShieldAlert size={16} /> {busy ? "Opening ticket…" : "Open dispute ticket"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
