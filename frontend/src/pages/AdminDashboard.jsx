import { useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, Clock, MapPin, ShieldAlert, Star, TrendingUp, Users } from "lucide-react";
import api, { errorMessage } from "../api/client";
import usePolling from "../hooks/usePolling";
import { Alert, taka } from "../components/ui";
import AdminTabs from "../components/admin/AdminTabs";
import { DISPUTE_CATEGORY_LABELS } from "../components/disputes/DisputeStatusBadge";


function KpiCard({ label, value, sub, icon: Icon, tone = "text-ink" }) {
  return (
    <div className="panel !p-4 flex items-start justify-between gap-3">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-ink/50">{label}</p>
        <p className={`mt-1 font-display text-2xl font-bold ${tone}`}>{value}</p>
        {sub && <p className="mt-0.5 text-xs text-ink/55">{sub}</p>}
      </div>
      {Icon && (
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-lagoon-tint text-lagoon-dark">
          <Icon size={18} />
        </span>
      )}
    </div>
  );
}


function HorizontalBars({ rows, labelOf, valueOf, subOf, barClass = "bg-lagoon" }) {
  const max = Math.max(1, ...rows.map(valueOf));
  return (
    <div className="space-y-2.5">
      {rows.map((r, idx) => {
        const val = valueOf(r);
        const pct = Math.max(4, Math.round((val / max) * 100));
        return (
          <div key={idx} className="space-y-1">
            <div className="flex items-baseline justify-between gap-2 text-xs">
              <span className="font-semibold text-ink truncate">{labelOf(r)}</span>
              <span className="shrink-0 text-ink/70">{subOf(r)}</span>
            </div>
            <div className="h-2.5 overflow-hidden rounded-full bg-paper">
              <div className={`h-full rounded-full ${barClass}`} style={{ width: `${pct}%` }} />
            </div>
          </div>
        );
      })}
    </div>
  );
}

function VerticalBars({ points, labelOf, valueOf, titleOf, height = 150, barClass = "bg-emerald-600" }) {
  const max = Math.max(1, ...points.map(valueOf));
  return (
    <div className="flex items-end gap-2 pt-2" style={{ height: height + 36 }}>
      {points.map((p, i) => {
        const v = valueOf(p);
        const h = v > 0 ? Math.max(8, Math.round((v / max) * height)) : 4;
        return (
          <div key={i} className="flex flex-1 flex-col items-center justify-end gap-1" title={titleOf(p)}>
            <span className="text-[10px] font-semibold text-ink/60">{v > 0 ? taka(v) : "—"}</span>
            <div className={`w-full max-w-[44px] rounded-t-md ${v > 0 ? barClass : "bg-line"}`} style={{ height: h }} />
            <span className="text-[11px] font-medium text-ink/60">{labelOf(p)}</span>
          </div>
        );
      })}
    </div>
  );
}

export default function AdminDashboard() {
  const [days, setDays] = useState(180);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  usePolling(() => {
    api.get("/admin/analytics/overview", { params: { days } })
      .then(({ data: d }) => { setData(d); setError(""); })
      .catch((e) => setError(errorMessage(e)));
  }, [days], 30000);

  const k = data?.kpis;
  const lat = data?.response_latencies;

  return (
    <main className="mx-auto max-w-6xl space-y-6 px-4 py-8">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-3xl font-bold">Platform Performance Dashboard</h1>
          <p className="text-ink/60">Regional demand analytics, category volumes, technician response latencies, and platform commission earnings.</p>
        </div>
        <div>
          <label className="label" htmlFor="win">Time Window</label>
          <select id="win" className="input !w-auto" value={days} onChange={(e) => setDays(Number(e.target.value))}>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
            <option value={180}>Last 6 months</option>
            <option value={365}>Last 12 months</option>
          </select>
        </div>
      </div>

      <AdminTabs />
      <Alert>{error}</Alert>

      {!data ? (
        <p className="py-12 text-center text-ink/60">Loading macro-level analytics…</p>
      ) : (
        <>
          {/* KPI Row */}
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <KpiCard
              label="Platform Commission"
              value={taka(k.total_commission)}
              sub={`${k.commission_rate_pct}% fee on ${taka(k.total_gmv)} GMV`}
              icon={TrendingUp}
              tone="text-emerald-700"
            />
            <KpiCard
              label="Total Order Volume"
              value={k.total_bookings}
              sub={`${k.completed_bookings} completed (${k.completion_rate_pct}%) · ${k.active_bookings} active`}
              icon={BarChart3}
            />
            <KpiCard
              label="Avg Response Latency"
              value={`${k.avg_response_latency_minutes} min`}
              sub={`Median ${k.median_response_latency_minutes}m · ${lat.sla_under_60m_pct}% under 60m SLA`}
              icon={Clock}
              tone="text-lagoon-dark"
            />
            <KpiCard
              label="Quality & Trust"
              value={`${k.avg_platform_rating.toFixed(2)} ★`}
              sub={`${k.open_disputes} open disputes · ${k.verified_providers}/${k.active_providers} verified pros`}
              icon={Star}
            />
          </div>

          {/* Quick Alert Bar for Admin Actions */}
          {(k.open_disputes > 0 || k.pending_documents > 0) && (
            <div className="panel flex flex-wrap items-center justify-between gap-3 !bg-marigold-tint/50 border-marigold/40">
              <p className="flex items-center gap-2 text-sm font-medium text-ink">
                <ShieldAlert size={17} className="text-amber-700" />
                Action needed: <b>{k.open_disputes}</b> active dispute{k.open_disputes === 1 ? "" : "s"} and <b>{k.pending_documents}</b> pending provider credential document{k.pending_documents === 1 ? "" : "s"}.
              </p>
              <div className="flex gap-2">
                <Link to="/admin/disputes" className="btn-ghost !py-1.5 text-xs">Open Dispute Queue</Link>
                <Link to="/admin/verifications" className="btn-primary !py-1.5 text-xs">Review Documents</Link>
              </div>
            </div>
          )}

          {/* Area Demand + Category Volumes */}
          <div className="grid gap-5 lg:grid-cols-2">
            <section className="panel space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="flex items-center gap-2 text-lg font-semibold">
                    <MapPin size={18} className="text-lagoon" /> Area-Wise Service Demand
                  </h2>
                  <p className="text-xs text-ink/55">Regional booking density for workforce allocation across Dhaka</p>
                </div>
                <span className="text-xs font-semibold text-ink/50">{data.area_demand.length} areas</span>
              </div>
              {data.area_demand.length === 0 ? (
                <p className="text-sm text-ink/55">No regional booking data in this window.</p>
              ) : (
                <HorizontalBars
                  rows={data.area_demand.slice(0, 8)}
                  labelOf={(r) => r.area}
                  valueOf={(r) => r.bookings}
                  subOf={(r) => `${r.bookings} orders · ${taka(r.gmv)} GMV`}
                  barClass="bg-lagoon"
                />
              )}
            </section>

            <section className="panel space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="flex items-center gap-2 text-lg font-semibold">
                    <BarChart3 size={18} className="text-indigo-600" /> Category Order Volumes
                  </h2>
                  <p className="text-xs text-ink/55">Top requested residential services &amp; share of total bookings</p>
                </div>
                <span className="text-xs font-semibold text-ink/50">{data.category_volumes.length} services</span>
              </div>
              {data.category_volumes.length === 0 ? (
                <p className="text-sm text-ink/55">No category bookings yet.</p>
              ) : (
                <HorizontalBars
                  rows={data.category_volumes.slice(0, 8)}
                  labelOf={(r) => r.parent_name ? `${r.category_name} (${r.parent_name})` : r.category_name}
                  valueOf={(r) => r.bookings}
                  subOf={(r) => `${r.bookings} (${r.share_pct}%) · Fee ${taka(r.commission)}`}
                  barClass="bg-indigo-600"
                />
              )}
            </section>
          </div>

          {/* Platform Commission Earnings (6-Month Series) */}
          <section className="panel space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-lg font-semibold">Platform Commission Earnings (Last 6 Months)</h2>
                <p className="text-xs text-ink/55">Monthly gross merchandise value (GMV), commission earned, and net technician payouts</p>
              </div>
              <span className="rounded-full bg-emerald-50 border border-emerald-200 px-3 py-1 text-xs font-bold text-emerald-800">
                Total Earned: {taka(k.total_commission)}
              </span>
            </div>

            <VerticalBars
              points={data.monthly_earnings}
              labelOf={(p) => p.label.split(" ")[0]}
              valueOf={(p) => Number(p.commission)}
              titleOf={(p) => `${p.label}: Commission ${taka(p.commission)} (GMV ${taka(p.gmv)})`}
            />

            <div className="overflow-x-auto border-t border-line pt-3">
              <table className="w-full text-sm">
                <thead>
                  <tr className="text-left text-xs text-ink/50">
                    <th className="py-1.5 font-medium">Month</th>
                    <th className="text-right font-medium">Orders</th>
                    <th className="text-right font-medium">Completed</th>
                    <th className="text-right font-medium">GMV</th>
                    <th className="text-right font-medium">Commission ({k.commission_rate_pct}%)</th>
                    <th className="text-right font-medium">Provider Payouts</th>
                  </tr>
                </thead>
                <tbody>
                  {[...data.monthly_earnings].reverse().map((m) => (
                    <tr key={m.month} className="border-t border-line/60">
                      <td className="py-1.5 font-medium">{m.label}</td>
                      <td className="text-right">{m.bookings}</td>
                      <td className="text-right">{m.completed}</td>
                      <td className="text-right">{taka(m.gmv)}</td>
                      <td className="text-right font-bold text-emerald-700">{taka(m.commission)}</td>
                      <td className="text-right text-ink/70">{taka(m.net_payout)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>

          {/* Technician Response Latencies + Dispute Health */}
          <div className="grid gap-5 lg:grid-cols-3">
            <section className="panel space-y-4 lg:col-span-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="flex items-center gap-2 text-lg font-semibold">
                    <Clock size={18} className="text-lagoon" /> Technician Response Latencies
                  </h2>
                  <p className="text-xs text-ink/55">Measured from booking creation to technician&apos;s first quotation/response ({lat.sample_size} sampled jobs)</p>
                </div>
                <span className="rounded-full bg-lagoon-tint px-3 py-1 text-xs font-bold text-lagoon-dark">
                  SLA &lt; 60m: {lat.sla_under_60m_pct}%
                </span>
              </div>

              <div className="grid grid-cols-5 gap-2 text-center">
                {lat.buckets.map((b) => (
                  <div key={b.label} className="rounded-lg border border-line bg-paper/60 p-2.5">
                    <p className="font-display text-xl font-bold text-ink">{b.count}</p>
                    <p className="text-[11px] text-ink/60">{b.label}</p>
                  </div>
                ))}
              </div>

              {lat.by_provider.length > 0 && (
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead>
                      <tr className="text-left text-xs text-ink/50">
                        <th className="py-1.5 font-medium">Technician</th>
                        <th className="text-right font-medium">Jobs Quoted</th>
                        <th className="text-right font-medium">Avg Latency</th>
                        <th className="text-right font-medium">Fastest / Slowest</th>
                        <th className="text-right font-medium">Rating</th>
                      </tr>
                    </thead>
                    <tbody>
                      {lat.by_provider.map((p) => (
                        <tr key={p.provider_id} className="border-t border-line/60">
                          <td className="py-2">
                            <p className="font-semibold">{p.full_name}</p>
                            <p className="text-xs text-ink/50">{p.headline}</p>
                          </td>
                          <td className="text-right">{p.jobs_quoted}</td>
                          <td className="text-right">
                            <span className={`rounded-full px-2 py-0.5 text-xs font-bold ${p.avg_latency_minutes <= 30 ? "bg-emerald-50 text-emerald-800" : p.avg_latency_minutes <= 60 ? "bg-amber-50 text-amber-800" : "bg-red-50 text-danger"}`}>
                              {p.avg_latency_minutes} min
                            </span>
                          </td>
                          <td className="text-right text-xs text-ink/60">{p.min_latency_minutes}m / {p.max_latency_minutes}m</td>
                          <td className="text-right font-semibold">{p.avg_rating.toFixed(1)} ★</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>

            <section className="panel space-y-4">
              <h2 className="flex items-center gap-2 text-lg font-semibold">
                <Users size={18} className="text-lagoon" /> Disputes &amp; Network
              </h2>
              <div className="grid grid-cols-2 gap-2 text-center">
                <div className="rounded-lg bg-paper p-3"><p className="text-xs text-ink/55">Customers</p><p className="font-display text-xl font-bold">{k.active_customers}</p></div>
                <div className="rounded-lg bg-paper p-3"><p className="text-xs text-ink/55">Providers</p><p className="font-display text-xl font-bold">{k.active_providers}</p></div>
                <div className="rounded-lg bg-amber-50 p-3"><p className="text-xs text-amber-800">Open Disputes</p><p className="font-display text-xl font-bold text-amber-900">{data.dispute_summary.open + data.dispute_summary.under_review}</p></div>
                <div className="rounded-lg bg-emerald-50 p-3"><p className="text-xs text-emerald-800">Resolved</p><p className="font-display text-xl font-bold text-emerald-900">{data.dispute_summary.resolved}</p></div>
              </div>

              <div className="space-y-2 border-t border-line pt-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-ink/50">Disputes by Root Cause</p>
                {data.dispute_summary.by_category.length === 0 ? (
                  <p className="text-xs text-ink/55">No disputes recorded.</p>
                ) : (
                  <ul className="space-y-1.5 text-sm">
                    {data.dispute_summary.by_category.map((c) => (
                      <li key={c.category} className="flex justify-between">
                        <span className="text-ink/80">{DISPUTE_CATEGORY_LABELS[c.category] ?? c.category}</span>
                        <span className="font-bold">{c.count}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </section>
          </div>
        </>
      )}
    </main>
  );
}
