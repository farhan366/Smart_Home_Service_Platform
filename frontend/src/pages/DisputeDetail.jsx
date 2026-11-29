import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, CheckCircle2, Download, FileText, Image as ImageIcon, Paperclip, Send, ShieldAlert, Upload } from "lucide-react";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import usePolling from "../hooks/usePolling";
import { Alert, taka } from "../components/ui";
import { DISPUTE_CATEGORY_LABELS, DisputeStatusBadge, PriorityBadge } from "../components/disputes/DisputeStatusBadge";
import { fmtDateTime } from "../utils/format";

function EvidenceItem({ disputeId, ev }) {
  const [previewUrl, setPreviewUrl] = useState(null);
  const isImg = ev.mime_type?.startsWith("image/");

  useEffect(() => {
    if (!isImg) return undefined;
    let url = null;
    api.get(`/disputes/${disputeId}/evidence/${ev.id}/file`, { responseType: "blob" })
      .then(({ data }) => {
        url = URL.createObjectURL(data);
        setPreviewUrl(url);
      })
      .catch(() => {});
    return () => { if (url) URL.revokeObjectURL(url); };
  }, [disputeId, ev.id, isImg]);

  const download = async () => {
    try {
      const { data } = await api.get(`/disputes/${disputeId}/evidence/${ev.id}/file`, { responseType: "blob" });
      const url = URL.createObjectURL(data);
      const a = document.createElement("a");
      a.href = url;
      a.download = ev.original_filename;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch {}
  };

  return (
    <div className="rounded-xl border border-line bg-paper/40 p-3 space-y-2">
      {isImg && previewUrl ? (
        <img src={previewUrl} alt={ev.caption || ev.original_filename} className="h-36 w-full rounded-lg object-cover border border-line/60" />
      ) : (
        <div className="grid h-24 place-items-center rounded-lg bg-white border border-line/60 text-ink/40">
          {isImg ? <ImageIcon size={28} /> : <FileText size={28} />}
        </div>
      )}
      <div className="space-y-0.5">
        <p className="truncate text-xs font-semibold text-ink">{ev.original_filename}</p>
        {ev.caption && <p className="text-xs text-ink/70">{ev.caption}</p>}
        <p className="text-[11px] text-ink/50 capitalize">By {ev.uploader_name} ({ev.uploader_role})</p>
      </div>
      <button type="button" onClick={download} className="btn-ghost w-full !py-1 text-xs">
        <Download size={13} /> Download
      </button>
    </div>
  );
}

export default function DisputeDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const [dispute, setDispute] = useState(null);
  const [error, setError] = useState("");
  const [actionError, setActionError] = useState("");
  const [okMsg, setOkMsg] = useState("");
  const [busy, setBusy] = useState(false);

  const [comment, setComment] = useState("");
  const [file, setFile] = useState(null);
  const [caption, setCaption] = useState("");

  // Admin resolution controls
  const [nextStatus, setNextStatus] = useState("under_review");
  const [priority, setPriority] = useState("medium");
  const [refundAmount, setRefundAmount] = useState("");
  const [resolutionNote, setResolutionNote] = useState("");

  usePolling(() => {
    api.get(`/disputes/${id}`)
      .then(({ data }) => {
        setDispute(data);
        setError("");
      })
      .catch((e) => setError(errorMessage(e)));
  }, [id], 12000);

  useEffect(() => {
    if (dispute) {
      setNextStatus(dispute.status);
      setPriority(dispute.priority);
      if (dispute.disputed_amount != null && refundAmount === "") {
        setRefundAmount(String(dispute.disputed_amount));
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [dispute?.id]);

  const backPath =
    user?.role === "admin" ? "/admin/disputes" : user?.role === "provider" ? "/provider/disputes" : "/disputes";

  const postComment = async (e) => {
    e.preventDefault();
    setBusy(true);
    setActionError("");
    setOkMsg("");
    try {
      const { data } = await api.post(`/disputes/${id}/comment`, { message: comment.trim() });
      setDispute(data);
      setComment("");
      setOkMsg("Response added to the ticket timeline.");
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const uploadEvidence = async (e) => {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setActionError("");
    setOkMsg("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      if (caption.trim()) fd.append("caption", caption.trim());
      await api.post(`/disputes/${id}/evidence`, fd, { headers: { "Content-Type": "multipart/form-data" } });
      const { data } = await api.get(`/disputes/${id}`);
      setDispute(data);
      setFile(null);
      setCaption("");
      setOkMsg("Evidence uploaded securely.");
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const resolveTicket = async (e) => {
    e.preventDefault();
    setBusy(true);
    setActionError("");
    setOkMsg("");
    try {
      const body = {
        status: nextStatus,
        priority,
        resolution_note: resolutionNote.trim() || null,
        refund_amount: nextStatus === "resolved_refund" ? Number(refundAmount || 0) : null,
      };
      const { data } = await api.patch(`/disputes/${id}/status`, body);
      setDispute(data);
      setOkMsg("Dispute status updated.");
    } catch (err) {
      setActionError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  if (error && !dispute) {
    return (
      <main className="mx-auto max-w-xl space-y-4 px-4 py-16 text-center">
        <Alert>{error}</Alert>
        <Link to={backPath} className="btn-ghost"><ArrowLeft size={14} /> Back to disputes</Link>
      </main>
    );
  }
  if (!dispute) return <p className="p-10 text-center text-ink/60">Loading dispute ticket…</p>;

  const isClosed = ["resolved_refund", "resolved_rework", "rejected"].includes(dispute.status);

  return (
    <main className="mx-auto max-w-4xl space-y-5 px-4 py-8">
      <Link to={backPath} className="inline-flex items-center gap-1 text-sm text-ink/60 hover:text-ink">
        <ArrowLeft size={14} /> Back to disputes
      </Link>

      <header className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="font-mono text-sm font-bold text-lagoon-dark">{dispute.ticket_code}</span>
            <DisputeStatusBadge status={dispute.status} />
            <PriorityBadge priority={dispute.priority} />
          </div>
          <h1 className="text-2xl font-bold sm:text-3xl">{dispute.subject}</h1>
          <p className="text-sm text-ink/60">
            {DISPUTE_CATEGORY_LABELS[dispute.category] ?? dispute.category} · Booking #{dispute.booking_id} ({dispute.service_name}) · {dispute.service_area ?? "Dhaka"}
          </p>
        </div>
        {dispute.disputed_amount != null && (
          <div className="rounded-xl border border-line bg-white px-4 py-2.5 text-right">
            <p className="text-xs text-ink/50">Disputed Amount</p>
            <p className="font-display text-xl font-bold">{taka(dispute.disputed_amount)}</p>
          </div>
        )}
      </header>

      <Alert>{actionError}</Alert>
      <Alert kind="ok">{okMsg}</Alert>

      {isClosed && dispute.resolution_note && (
        <section className="panel border-emerald-200 bg-emerald-50/60 space-y-1.5">
          <p className="flex items-center gap-1.5 text-sm font-bold text-emerald-900">
            <CheckCircle2 size={16} className="text-emerald-600" /> Official Support Resolution
          </p>
          <p className="text-sm text-emerald-950">{dispute.resolution_note}</p>
          <p className="text-xs text-emerald-800/80">
            {dispute.refund_amount != null && <>Approved Refund: <b>{taka(dispute.refund_amount)}</b> · </>}
            Resolved by {dispute.resolved_by_name ?? "Support Admin"} {dispute.resolved_at ? `on ${fmtDateTime(dispute.resolved_at)}` : ""}
          </p>
        </section>
      )}

      <section className="panel space-y-4">
        <div className="grid gap-3 text-sm sm:grid-cols-3 border-b border-line pb-3">
          <div><p className="text-xs text-ink/50">Customer</p><p className="font-semibold">{dispute.customer_name}</p></div>
          <div><p className="text-xs text-ink/50">Technician</p><p className="font-semibold">{dispute.provider_name}</p><p className="text-xs text-ink/55">{dispute.provider_headline}</p></div>
          <div><p className="text-xs text-ink/50">Booking Value</p><p className="font-semibold">{dispute.booking_amount != null ? taka(dispute.booking_amount) : "—"}</p></div>
        </div>
        <div>
          <p className="text-xs font-semibold uppercase tracking-wide text-ink/50">Complaint Details</p>
          <p className="mt-1 whitespace-pre-line text-sm text-ink/85">{dispute.description}</p>
        </div>
      </section>

      {/* Media Evidence Gallery + Upload */}
      <section className="panel space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="flex items-center gap-2 text-lg font-semibold">
            <Paperclip size={17} className="text-lagoon" /> Evidence &amp; Media ({dispute.evidences.length})
          </h2>
        </div>

        {dispute.evidences.length === 0 ? (
          <p className="text-sm text-ink/55">No photos or receipts uploaded yet.</p>
        ) : (
          <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-3">
            {dispute.evidences.map((ev) => (
              <EvidenceItem key={ev.id} disputeId={dispute.id} ev={ev} />
            ))}
          </div>
        )}

        {(!isClosed || user?.role === "admin") && (
          <form onSubmit={uploadEvidence} className="rounded-xl border border-dashed border-line bg-paper/50 p-4 space-y-3">
            <p className="text-xs font-semibold text-ink/70 flex items-center gap-1.5">
              <Upload size={14} className="text-lagoon" /> Upload additional evidence (JPG, PNG, WEBP or PDF · max 5 MB)
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              <input
                type="file"
                accept="image/jpeg,image/png,image/webp,application/pdf"
                className="text-xs text-ink/70"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
              <input
                className="input !py-1.5 text-xs"
                placeholder="Caption (e.g. Receipt photo / water leak)"
                value={caption}
                onChange={(e) => setCaption(e.target.value)}
              />
            </div>
            <button className="btn-ghost !py-1.5 text-xs" disabled={busy || !file}>
              <Upload size={13} /> Upload file
            </button>
          </form>
        )}
      </section>

      {/* Admin Resolution Panel */}
      {user?.role === "admin" && (
        <form onSubmit={resolveTicket} className="panel border-lagoon/40 bg-lagoon-tint/25 space-y-4">
          <h2 className="flex items-center gap-2 text-lg font-semibold text-lagoon-dark">
            <ShieldAlert size={18} /> Admin Resolution Controls
          </h2>
          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label className="label" htmlFor="st">Ticket Status</label>
              <select id="st" className="input" value={nextStatus} onChange={(e) => setNextStatus(e.target.value)}>
                <option value="open">Open</option>
                <option value="under_review">Under Review</option>
                <option value="awaiting_info">Awaiting Info</option>
                <option value="resolved_refund">Resolve with Refund</option>
                <option value="resolved_rework">Resolve with Free Rework</option>
                <option value="rejected">Reject Dispute</option>
              </select>
            </div>
            <div>
              <label className="label" htmlFor="pr">Priority</label>
              <select id="pr" className="input" value={priority} onChange={(e) => setPriority(e.target.value)}>
                <option value="low">Low</option>
                <option value="medium">Medium</option>
                <option value="high">High</option>
                <option value="urgent">Urgent</option>
              </select>
            </div>
            {nextStatus === "resolved_refund" && (
              <div>
                <label className="label" htmlFor="rf">Refund Amount (৳)</label>
                <input id="rf" type="number" min="1" step="1" className="input" required value={refundAmount} onChange={(e) => setRefundAmount(e.target.value)} />
              </div>
            )}
          </div>
          <div>
            <label className="label" htmlFor="rn">Resolution / Investigation Note</label>
            <textarea
              id="rn"
              className="input"
              rows={3}
              value={resolutionNote}
              onChange={(e) => setResolutionNote(e.target.value)}
              placeholder="Explain the support decision, rework schedule, or refund details..."
            />
          </div>
          <button className="btn-primary" disabled={busy}>Update ticket status</button>
        </form>
      )}

      {/* Resolution Timeline + Reply */}
      <section className="panel space-y-4">
        <h2 className="text-lg font-semibold">Resolution Timeline</h2>
        <ul className="space-y-3">
          {dispute.events.map((ev) => (
            <li key={ev.id} className="flex gap-3 text-sm">
              <span className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${ev.actor_role === "admin" ? "bg-emerald-600" : ev.actor_role === "provider" ? "bg-amber-500" : "bg-lagoon"}`} />
              <div className="flex-1 rounded-lg bg-paper/70 px-3.5 py-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-xs font-bold text-ink">
                    {ev.actor_name || ev.actor_role}
                    <span className="ml-1.5 rounded bg-white px-1.5 py-0.5 text-[10px] font-semibold uppercase text-ink/60 ring-1 ring-line">
                      {ev.actor_role}
                    </span>
                  </p>
                  <span className="text-[11px] text-ink/45">{fmtDateTime(ev.created_at)}</span>
                </div>
                <p className="mt-1 text-sm text-ink/85 whitespace-pre-line">{ev.message}</p>
              </div>
            </li>
          ))}
        </ul>

        {(!isClosed || user?.role === "admin") && (
          <form onSubmit={postComment} className="flex flex-col gap-2 border-t border-line pt-4 sm:flex-row">
            <input
              className="input flex-1"
              value={comment}
              onChange={(e) => setComment(e.target.value)}
              placeholder={user?.role === "provider" ? "Submit your explanation or rework offer..." : "Add a follow-up message..."}
            />
            <button className="btn-primary shrink-0" disabled={busy || comment.trim().length < 3}>
              <Send size={15} /> Send update
            </button>
          </form>
        )}
      </section>
    </main>
  );
}
