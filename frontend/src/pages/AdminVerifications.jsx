import { useState } from "react";
import { BadgeCheck, Check, Download, PhoneCall, ShieldCheck, X } from "lucide-react";
import api, { errorMessage } from "../api/client";
import usePolling from "../hooks/usePolling";
import { Alert } from "../components/ui";
import AdminTabs from "../components/admin/AdminTabs";
import { fmtDateTime } from "../utils/format";


export default function AdminVerifications() {
  const [pendingDocs, setPendingDocs] = useState(null);
  const [providers, setProviders] = useState(null);
  const [error, setError] = useState("");
  const [ok, setOk] = useState("");
  const [busyId, setBusyId] = useState(null);

  const load = () => {
    Promise.all([
      api.get("/providers/admin/documents/pending"),
      api.get("/admin/analytics/providers"),
    ])
      .then(([docsRes, provRes]) => {
        setPendingDocs(docsRes.data);
        setProviders(provRes.data);
        setError("");
      })
      .catch((e) => setError(errorMessage(e)));
  };

  usePolling(load, [], 20000);

  const reviewDoc = async (docId, status) => {
    let review_note = null;
    if (status === "rejected") {
      review_note = window.prompt("Enter reason for rejecting this document:");
      if (!review_note || !review_note.trim()) return;
    }
    setBusyId(`doc-${docId}`);
    setError("");
    setOk("");
    try {
      await api.patch(`/providers/admin/documents/${docId}/review`, { status, review_note });
      setOk(`Document #${docId} ${status}.`);
      load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  const downloadDoc = async (doc) => {
    try {
      const { data } = await api.get(`/providers/documents/${doc.id}/file`, { responseType: "blob" });
      const url = URL.createObjectURL(data);
      const a = document.createElement("a");
      a.href = url;
      a.download = doc.original_filename;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (e) {
      setError(errorMessage(e));
    }
  };

  const toggleContact = async (p) => {
    setBusyId(`p-${p.id}`);
    setError("");
    setOk("");
    try {
      await api.patch(`/providers/admin/${p.id}/contact-verification`, { verified: !p.is_contact_verified });
      setOk(`Updated contact verification for ${p.full_name}.`);
      load();
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <main className="mx-auto max-w-6xl space-y-6 px-4 py-8">
      <div>
        <h1 className="text-3xl font-bold">Provider Verifications</h1>
        <p className="text-ink/60">Approve trade credentials and manage verified contact badges across the technician network.</p>
      </div>
      <AdminTabs />
      <Alert>{error}</Alert>
      <Alert kind="ok">{ok}</Alert>

      <section className="panel space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-semibold">
          <ShieldCheck size={18} className="text-lagoon" /> Pending Credential Documents ({pendingDocs?.length ?? 0})
        </h2>
        {pendingDocs === null ? (
          <p className="text-sm text-ink/60">Loading pending documents…</p>
        ) : pendingDocs.length === 0 ? (
          <p className="text-sm text-ink/60">All submitted provider documents have been reviewed.</p>
        ) : (
          <ul className="divide-y divide-line">
            {pendingDocs.map((d) => (
              <li key={d.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                <div>
                  <p className="font-semibold">{d.title}</p>
                  <p className="text-xs text-ink/60">
                    Type: <span className="uppercase">{d.doc_type.replace("_", " ")}</span> · File: {d.original_filename} · Uploaded {fmtDateTime(d.created_at)}
                  </p>
                </div>
                <div className="flex flex-wrap gap-2">
                  <button className="btn-ghost !py-1.5 text-xs" onClick={() => downloadDoc(d)}><Download size={14} /> Inspect</button>
                  <button className="btn-primary !py-1.5 text-xs" disabled={busyId === `doc-${d.id}`} onClick={() => reviewDoc(d.id, "approved")}>
                    <Check size={14} /> Approve
                  </button>
                  <button className="btn-danger !py-1.5 text-xs" disabled={busyId === `doc-${d.id}`} onClick={() => reviewDoc(d.id, "rejected")}>
                    <X size={14} /> Reject
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="panel space-y-4">
        <h2 className="text-lg font-semibold">Technician Verification Directory</h2>
        {providers === null ? (
          <p className="text-sm text-ink/60">Loading providers…</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-ink/50">
                  <th className="py-2 font-medium">Technician</th>
                  <th className="py-2 font-medium">Contact</th>
                  <th className="py-2 font-medium">Badges</th>
                  <th className="py-2 text-right font-medium">Rating / Jobs</th>
                  <th className="py-2 text-right font-medium">Action</th>
                </tr>
              </thead>
              <tbody>
                {providers.map((p) => (
                  <tr key={p.id} className="border-t border-line/60">
                    <td className="py-2.5">
                      <p className="font-semibold">{p.full_name}</p>
                      <p className="text-xs text-ink/55">{p.headline || "No headline yet"}</p>
                    </td>
                    <td className="py-2.5 text-xs text-ink/70">
                      <p>{p.email}</p>
                      <p>{p.phone || "—"}</p>
                    </td>
                    <td className="py-2.5">
                      <div className="flex flex-wrap gap-1.5">
                        <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${p.is_credential_verified ? "bg-marigold-tint text-ink" : "bg-paper text-ink/50"}`}>
                          <BadgeCheck size={12} /> {p.is_credential_verified ? "Credentials OK" : "Unverified"}
                        </span>
                        <span className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-semibold ${p.is_contact_verified ? "bg-lagoon-tint text-lagoon-dark" : "bg-paper text-ink/50"}`}>
                          <PhoneCall size={11} /> {p.is_contact_verified ? "Contact OK" : "Unverified"}
                        </span>
                      </div>
                    </td>
                    <td className="py-2.5 text-right text-xs">
                      <b>{p.avg_rating.toFixed(1)} ★</b> ({p.rating_count}) · {p.completed_jobs} jobs
                    </td>
                    <td className="py-2.5 text-right">
                      <button
                        className="btn-ghost !py-1 text-xs"
                        disabled={busyId === `p-${p.id}`}
                        onClick={() => toggleContact(p)}
                      >
                        {p.is_contact_verified ? "Revoke contact" : "Verify contact"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </main>
  );
}
