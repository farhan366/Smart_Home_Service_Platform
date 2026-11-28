import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, BadgeCheck, CalendarClock, CloudRain, Cpu, Flame, Leaf, RefreshCw, Snowflake, Sparkles, Sun } from "lucide-react";
import api, { errorMessage } from "../api/client";
import { Alert, Rating, taka } from "../components/ui";

const SEASONS = [
  { key: "", label: "Current Month (Auto)", icon: CalendarClock },
  { key: "pre_summer", label: "Pre-Summer (Mar)", icon: Sun },
  { key: "monsoon", label: "Monsoon (Jul)", icon: CloudRain },
  { key: "post_monsoon", label: "Post-Monsoon (Oct)", icon: Leaf },
  { key: "winter", label: "Winter (Dec)", icon: Snowflake },
];

const URGENCY_BADGE = {
  overdue: ["Overdue Maintenance", "bg-red-50 text-danger border-danger/30"],
  due_soon: ["Due Soon", "bg-amber-50 text-amber-800 border-amber-200"],
  seasonal_pick: ["Seasonal Trigger", "bg-sky-50 text-sky-800 border-sky-200"],
  cross_service: ["Cross-Service Pick", "bg-violet-50 text-violet-800 border-violet-200"],
  proactive: ["Proactive Care", "bg-emerald-50 text-emerald-800 border-emerald-200"],
};

function SignalBar({ label, value, color }) {
  const pct = Math.round(Number(value) * 100);
  return (
    <div className="flex items-center gap-2.5 text-xs">
      <span className="w-36 text-ink/70">{label}</span>
      <span className="h-2 flex-1 overflow-hidden rounded-full bg-line/70">
        <span className={`block h-full rounded-full ${color}`} style={{ width: `${Math.max(3, pct)}%` }} />
      </span>
      <span className="w-9 text-right font-semibold text-ink/80">{pct}%</span>
    </div>
  );
}

export default function SmartRecommendations() {
  const [season, setSeason] = useState("");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [expanded, setExpanded] = useState({});

  const load = (selectedSeason) => {
    setLoading(true);
    setError("");
    const params = { limit: 6 };
    if (selectedSeason) params.season = selectedSeason;
    api.get("/recommendations/me", { params })
      .then(({ data: d }) => setData(d))
      .catch((e) => setError(errorMessage(e)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load(season);
  }, [season]);

  const meta = data?.metadata;

  return (
    <main className="mx-auto max-w-5xl space-y-6 px-4 py-8">
      <header className="rounded-2xl border border-lagoon/25 bg-gradient-to-br from-lagoon-tint/70 via-white to-marigold-tint/40 p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1.5">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-white px-3 py-1 text-xs font-bold text-lagoon-dark ring-1 ring-lagoon/20">
              <Cpu size={14} /> Hybrid AI Maintenance Engine (Scikit-Learn)
            </span>
            <h1 className="text-3xl font-bold text-ink">Proactive Home Care Picks</h1>
            <p className="max-w-2xl text-sm text-ink/70">
              Combines <b>Collaborative Filtering</b> (User &amp; Item Cosine Similarity), <b>Content-Based TF-IDF</b>, your household&apos;s <b>service frequency cycle</b>, and <b>Dhaka seasonal triggers</b> to predict what your home needs next.
            </p>
          </div>
          <button type="button" className="btn-ghost !py-1.5 text-xs" onClick={() => load(season)}>
            <RefreshCw size={14} /> Recompute
          </button>
        </div>

        {/* Season Simulator (great for testing & viva defense) */}
        <div className="flex flex-wrap items-center gap-2 border-t border-line/60 pt-3">
          <span className="text-xs font-semibold uppercase tracking-wide text-ink/55">Season Context:</span>
          {SEASONS.map(({ key, label, icon: Icon }) => (
            <button
              key={key || "auto"}
              type="button"
              onClick={() => setSeason(key)}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-semibold transition-colors ${
                season === key
                  ? "border-lagoon bg-lagoon text-white"
                  : "border-line bg-white text-ink/75 hover:border-lagoon"
              }`}
            >
              <Icon size={13} /> {label}
            </button>
          ))}
        </div>

        {meta && (
          <div className="flex flex-wrap gap-x-5 gap-y-1 text-xs text-ink/60">
            <span>Active Season: <b className="text-ink">{meta.active_season_label}</b></span>
            <span>Mode: <b className="text-ink">{meta.mode.replaceAll("_", " ")}</b></span>
            <span>Matrix: <b>{meta.users_in_matrix} households × {meta.categories_in_matrix} services</b></span>
            {meta.customer_area && <span>Your Area: <b>{meta.customer_area}</b></span>}
          </div>
        )}
      </header>

      <Alert>{error}</Alert>

      {loading && !data ? (
        <p className="py-12 text-center text-ink/60">Computing hybrid cosine-similarity recommendations…</p>
      ) : data && (
        <>
          <section className="grid gap-4 md:grid-cols-2">
            {data.recommendations.map((rec) => {
              const [urgLabel, urgCls] = URGENCY_BADGE[rec.urgency] ?? URGENCY_BADGE.proactive;
              const isOpen = Boolean(expanded[rec.category_id]);
              return (
                <article key={rec.category_id} className="panel flex flex-col justify-between space-y-4">
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-3">
                      <div className="flex items-start gap-3">
                        <span className="grid h-10 w-10 shrink-0 place-items-center rounded-xl bg-lagoon font-display text-sm font-bold text-white">
                          #{rec.rank}
                        </span>
                        <div>
                          <div className="flex flex-wrap items-center gap-2">
                            <h2 className="text-lg font-bold leading-tight">{rec.category_name}</h2>
                            <span className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${urgCls}`}>
                              {urgLabel}
                            </span>
                          </div>
                          <p className="text-xs text-ink/55">
                            {rec.parent_name ?? "Home Care"} · Recommended every {rec.recommended_cycle_days} days
                            {rec.days_since_last != null && <> · Last done <b>{rec.days_since_last}d ago</b></>}
                          </p>
                        </div>
                      </div>
                      <div className="text-right">
                        <p className="text-[10px] font-semibold uppercase text-ink/50">AI Score</p>
                        <p className="font-display text-2xl font-bold text-lagoon">{Math.round(rec.hybrid_score)}</p>
                      </div>
                    </div>

                    <ul className="space-y-1.5 text-sm text-ink/80">
                      {rec.reasons.map((r, i) => (
                        <li key={i} className="flex gap-2">
                          <Sparkles size={14} className="mt-0.5 shrink-0 text-marigold" />
                          <span>{r}</span>
                        </li>
                      ))}
                    </ul>

                    {isOpen && (
                      <div className="space-y-2 rounded-xl bg-paper p-3">
                        <p className="text-[11px] font-bold uppercase tracking-wide text-ink/50">Hybrid Signal Breakdown</p>
                        <SignalBar label="Collaborative (CF)" value={rec.signals.collaborative} color="bg-indigo-600" />
                        <SignalBar label="Content TF-IDF (CB)" value={rec.signals.content_based} color="bg-lagoon" />
                        <SignalBar label="Cycle Frequency" value={rec.signals.frequency} color="bg-amber-500" />
                        <SignalBar label="Seasonal Trigger" value={rec.signals.seasonal} color="bg-emerald-600" />
                      </div>
                    )}
                  </div>

                  <div className="space-y-3 border-t border-line pt-3">
                    {rec.top_provider && (
                      <div className="flex items-center justify-between gap-2 rounded-lg bg-paper/70 px-3 py-2 text-xs">
                        <div>
                          <p className="font-semibold text-ink flex items-center gap-1">
                            Top match: {rec.top_provider.headline || rec.top_provider.full_name}
                            {rec.top_provider.is_credential_verified && <BadgeCheck size={13} className="text-lagoon" />}
                          </p>
                          <div className="mt-0.5 flex items-center gap-2 text-ink/60">
                            <Rating value={rec.top_provider.avg_rating} count={rec.top_provider.rating_count} />
                            <span>· {taka(rec.top_provider.base_hourly_rate)}/hr</span>
                            {rec.top_provider.matched_area && <span>· {rec.top_provider.matched_area}</span>}
                          </div>
                        </div>
                        <Link to={`/providers/${rec.top_provider.provider_id}`} className="font-semibold text-lagoon hover:underline">
                          Profile
                        </Link>
                      </div>
                    )}

                    <div className="flex items-center justify-between gap-2">
                      <button
                        type="button"
                        className="btn-ghost !py-1.5 text-xs"
                        onClick={() => setExpanded((prev) => ({ ...prev, [rec.category_id]: !prev[rec.category_id] }))}
                      >
                        {isOpen ? "Hide AI signals" : "Inspect AI signals"}
                      </button>
                      <Link to={`/book?category_id=${rec.category_id}`} className="btn-primary !py-1.5 text-xs">
                        Book {rec.category_name} <ArrowRight size={14} />
                      </Link>
                    </div>
                  </div>
                </article>
              );
            })}
          </section>

          {/* Cross-Service Household Patterns */}
          {data.cross_service_patterns.length > 0 && (
            <section className="panel space-y-3">
              <div>
                <h2 className="flex items-center gap-2 text-lg font-semibold">
                  <Flame size={18} className="text-marigold" /> Cross-Service Household Patterns
                </h2>
                <p className="text-xs text-ink/55">Discovered automatically via Item-Item Cosine Similarity across household bookings</p>
              </div>
              <div className="grid gap-3 sm:grid-cols-2">
                {data.cross_service_patterns.map((p, idx) => (
                  <div key={idx} className="flex items-start justify-between gap-3 rounded-xl border border-line bg-paper/50 p-3.5">
                    <div className="space-y-1">
                      <p className="text-xs font-bold text-lagoon-dark">
                        {p.source_category_name} → {p.target_category_name}
                      </p>
                      <p className="text-xs text-ink/75">{p.insight}</p>
                    </div>
                    <Link to={`/book?category_id=${p.target_category_id}`} className="shrink-0 text-xs font-bold text-indigo-600 hover:underline">
                      Book →
                    </Link>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}
    </main>
  );
}
