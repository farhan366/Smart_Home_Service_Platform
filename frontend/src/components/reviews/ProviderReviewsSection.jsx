import { useEffect, useState } from "react";
import { MessageSquare, Star } from "lucide-react";
import api from "../../api/client";
import { fmtDate } from "../../utils/format";

function Meter({ label, value }) {
  const pct = Math.min(100, Math.max(0, (Number(value) / 5) * 100));
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs font-semibold text-slate-700">
        <span>{label}</span>
        <span>{Number(value).toFixed(1)} / 5</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-slate-100">
        <div className="h-full rounded-full bg-amber-400" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export default function ProviderReviewsSection({ providerId }) {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!providerId) return;
    let cancelled = false;
    api.get(`/reviews/provider/${providerId}`)
      .then(({ data: d }) => { if (!cancelled) setData(d); })
      .catch(() => {})
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [providerId]);

  if (loading) {
    return (
      <div className="rounded-2xl border border-slate-200/90 bg-white p-6 text-xs text-slate-500">
        Loading customer reviews…
      </div>
    );
  }
  if (!data) return null;

  const { summary, reviews } = data;

  return (
    <section className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-slate-100">
        <div className="flex items-center gap-2 text-slate-900 font-bold text-sm">
          <MessageSquare size={17} className="text-indigo-600" />
          <span>Verified Customer Reviews ({summary.rating_count})</span>
        </div>
        {summary.rating_count > 0 && (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 border border-amber-200 px-3 py-0.5 text-xs font-extrabold text-amber-800">
            <Star size={13} className="fill-amber-400 text-amber-400" />
            {summary.avg_overall.toFixed(2)} Overall
          </span>
        )}
      </div>

      {summary.rating_count === 0 ? (
        <p className="text-sm text-slate-500">No verified customer reviews yet. Be the first to rate after a completed booking.</p>
      ) : (
        <>
          <div className="grid gap-5 sm:grid-cols-2 rounded-xl bg-slate-50 p-4 border border-slate-100">
            <div className="space-y-2.5">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Performance Criteria</p>
              <Meter label="Punctuality" value={summary.avg_punctuality} />
              <Meter label="Technical Skill" value={summary.avg_technical_skill} />
              <Meter label="Behavioral Professionalism" value={summary.avg_professionalism} />
            </div>
            <div className="space-y-1.5">
              <p className="text-[11px] font-bold uppercase tracking-wider text-slate-400">Rating Distribution</p>
              {[5, 4, 3, 2, 1].map((star) => {
                const cnt = summary.distribution?.[star] ?? 0;
                const pct = summary.rating_count ? Math.round((cnt / summary.rating_count) * 100) : 0;
                return (
                  <div key={star} className="flex items-center gap-2 text-xs">
                    <span className="w-8 font-semibold text-slate-600">{star} ★</span>
                    <div className="h-2 flex-1 overflow-hidden rounded-full bg-slate-200">
                      <div className="h-full rounded-full bg-indigo-600" style={{ width: `${pct}%` }} />
                    </div>
                    <span className="w-7 text-right text-slate-500">{cnt}</span>
                  </div>
                );
              })}
            </div>
          </div>

          <ul className="divide-y divide-slate-100">
            {reviews.map((r) => (
              <li key={r.id} className="py-4 first:pt-0 last:pb-0 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-bold text-slate-900">{r.customer_name}</p>
                    <p className="text-[11px] text-slate-400">
                      {r.category_name ?? "Home Service"} · {fmtDate(r.created_at)}
                    </p>
                  </div>
                  <div className="flex items-center gap-1 rounded-lg bg-amber-50 px-2.5 py-1 text-xs font-bold text-amber-800">
                    <Star size={12} className="fill-amber-400 text-amber-400" /> {r.rating}.0
                  </div>
                </div>

                <div className="flex flex-wrap gap-2 text-[11px] font-semibold text-slate-600">
                  <span className="rounded-md bg-slate-100 px-2 py-0.5">Punctuality: {r.punctuality_rating}/5</span>
                  <span className="rounded-md bg-slate-100 px-2 py-0.5">Skill: {r.technical_skill_rating}/5</span>
                  <span className="rounded-md bg-slate-100 px-2 py-0.5">Professionalism: {r.professionalism_rating}/5</span>
                </div>

                {r.comment && <p className="text-sm text-slate-700 leading-relaxed">{r.comment}</p>}

                {r.provider_reply && (
                  <div className="ml-3 rounded-xl border-l-4 border-indigo-500 bg-indigo-50/50 px-3.5 py-2 text-xs text-slate-700">
                    <span className="font-bold text-indigo-800">Technician reply: </span>
                    {r.provider_reply}
                  </div>
                )}
              </li>
            ))}
          </ul>
        </>
      )}
    </section>
  );
}
