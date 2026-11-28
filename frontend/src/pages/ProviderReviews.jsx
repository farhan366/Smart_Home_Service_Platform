import { useState } from "react";
import { MessageSquare, Send, Star } from "lucide-react";
import api, { errorMessage } from "../api/client";
import usePolling from "../hooks/usePolling";
import { Alert } from "../components/ui";
import ProviderTabs from "../components/booking/ProviderTabs";
import { fmtDateTime } from "../utils/format";

export default function ProviderReviews() {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [replyingId, setReplyingId] = useState(null);
  const [replyText, setReplyText] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => {
    api.get("/reviews/me")
      .then(({ data: d }) => { setData(d); setError(""); })
      .catch((e) => setError(errorMessage(e)));
  };

  usePolling(load, [], 20000);

  const sendReply = async (reviewId) => {
    setBusy(true);
    setError("");
    try {
      const { data: updated } = await api.post(`/reviews/${reviewId}/reply`, { reply: replyText.trim() });
      setData((prev) => ({
        ...prev,
        reviews: prev.reviews.map((r) => (r.id === updated.id ? updated : r)),
      }));
      setReplyingId(null);
      setReplyText("");
    } catch (e) {
      setError(errorMessage(e));
    } finally {
      setBusy(false);
    }
  };

  const s = data?.summary;

  return (
    <main className="mx-auto max-w-4xl space-y-5 px-4 py-8">
      <div>
        <h1 className="text-3xl font-bold">Customer reviews</h1>
        <p className="text-ink/60">Track your ratings across punctuality, technical skill, and professionalism, and respond to clients.</p>
      </div>
      <ProviderTabs />
      <Alert>{error}</Alert>

      {!data ? (
        <p className="py-10 text-center text-ink/60">Loading reviews…</p>
      ) : (
        <>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="panel !p-4">
              <p className="text-xs uppercase tracking-wide text-ink/50">Overall</p>
              <p className="mt-1 flex items-center gap-1.5 font-display text-2xl font-bold">
                <Star size={20} className="fill-marigold text-marigold" /> {s.avg_overall.toFixed(2)}
              </p>
              <p className="text-xs text-ink/55">{s.rating_count} verified review{s.rating_count === 1 ? "" : "s"}</p>
            </div>
            <div className="panel !p-4">
              <p className="text-xs uppercase tracking-wide text-ink/50">Punctuality</p>
              <p className="mt-1 font-display text-2xl font-bold text-lagoon">{s.avg_punctuality.toFixed(1)} / 5</p>
              <p className="text-xs text-ink/55">On-time arrival</p>
            </div>
            <div className="panel !p-4">
              <p className="text-xs uppercase tracking-wide text-ink/50">Technical Skill</p>
              <p className="mt-1 font-display text-2xl font-bold text-lagoon">{s.avg_technical_skill.toFixed(1)} / 5</p>
              <p className="text-xs text-ink/55">Workmanship quality</p>
            </div>
            <div className="panel !p-4">
              <p className="text-xs uppercase tracking-wide text-ink/50">Professionalism</p>
              <p className="mt-1 font-display text-2xl font-bold text-lagoon">{s.avg_professionalism.toFixed(1)} / 5</p>
              <p className="text-xs text-ink/55">Conduct &amp; clarity</p>
            </div>
          </div>

          {data.reviews.length === 0 ? (
            <div className="panel py-10 text-center text-ink/60">
              <MessageSquare className="mx-auto mb-2 text-ink/30" />
              No customer reviews yet. Completed jobs rated by customers will appear here.
            </div>
          ) : (
            <ul className="space-y-4">
              {data.reviews.map((r) => (
                <li key={r.id} className="panel space-y-3">
                  <div className="flex flex-wrap items-start justify-between gap-2">
                    <div>
                      <p className="font-semibold">{r.customer_name}</p>
                      <p className="text-xs text-ink/55">Booking #{r.booking_id} · {r.category_name ?? "Home service"} · {fmtDateTime(r.created_at)}</p>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-full bg-marigold-tint px-3 py-1 text-sm font-bold text-ink">
                      <Star size={14} className="fill-marigold text-marigold" /> {r.rating}.0
                    </span>
                  </div>

                  <div className="flex flex-wrap gap-2 text-xs font-medium text-ink/75">
                    <span className="rounded-md bg-paper px-2.5 py-1">Punctuality: <b>{r.punctuality_rating}/5</b></span>
                    <span className="rounded-md bg-paper px-2.5 py-1">Technical skill: <b>{r.technical_skill_rating}/5</b></span>
                    <span className="rounded-md bg-paper px-2.5 py-1">Professionalism: <b>{r.professionalism_rating}/5</b></span>
                  </div>

                  {r.comment && <p className="text-sm text-ink/85">{r.comment}</p>}

                  {r.provider_reply ? (
                    <div className="rounded-lg border-l-4 border-lagoon bg-lagoon-tint/40 px-3.5 py-2 text-sm">
                      <p className="text-xs font-semibold text-lagoon-dark">Your reply</p>
                      <p className="mt-0.5 text-ink/85">{r.provider_reply}</p>
                    </div>
                  ) : replyingId === r.id ? (
                    <div className="space-y-2 rounded-lg bg-paper p-3">
                      <textarea
                        className="input"
                        rows={2}
                        value={replyText}
                        onChange={(e) => setReplyText(e.target.value)}
                        placeholder="Write a polite public response..."
                      />
                      <div className="flex gap-2">
                        <button className="btn-primary" disabled={busy || replyText.trim().length < 3} onClick={() => sendReply(r.id)}>
                          <Send size={14} /> Post reply
                        </button>
                        <button className="btn-ghost" onClick={() => { setReplyingId(null); setReplyText(""); }}>Cancel</button>
                      </div>
                    </div>
                  ) : (
                    <button className="btn-ghost !py-1.5 text-xs" onClick={() => { setReplyingId(r.id); setReplyText(""); }}>
                      <MessageSquare size={14} /> Reply to review
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </main>
  );
}
