import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, Cpu, Sparkles } from "lucide-react";
import api from "../../api/client";
import { useAuth } from "../../context/AuthContext";

export default function HomeAIPicks() {
  const { user } = useAuth();
  const [data, setData] = useState(null);

  useEffect(() => {
    let cancelled = false;
    api.get("/recommendations/seasonal", { params: { limit: 4 } })
      .then(({ data: d }) => { if (!cancelled) setData(d); })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [user?.id]);

  if (!data || !data.recommendations?.length) return null;

  return (
    <section className="mb-8 rounded-2xl border border-indigo-200/80 bg-gradient-to-r from-indigo-50/80 via-white to-sky-50/70 p-5 shadow-xs space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-indigo-700">
            <Cpu size={13} /> AI Proactive Maintenance · {data.metadata.active_season_label}
          </span>
          <h2 className="text-base font-extrabold text-slate-900">
            {user?.role === "customer" ? "Recommended for your home right now" : "Seasonal maintenance trending in Dhaka"}
          </h2>
        </div>
        {user?.role === "customer" && (
          <Link to="/recommendations" className="inline-flex items-center gap-1 text-xs font-bold text-indigo-600 hover:text-indigo-800">
            Explore full AI analysis <ArrowRight size={13} />
          </Link>
        )}
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        {data.recommendations.map((rec) => (
          <Link
            key={rec.category_id}
            to={user?.role === "customer" ? `/book?category_id=${rec.category_id}` : "/login"}
            className="group rounded-xl border border-slate-200/80 bg-white p-3.5 transition-all hover:border-indigo-400 hover:shadow-md flex flex-col justify-between gap-2"
          >
            <div className="space-y-1.5">
              <div className="flex items-center justify-between gap-1">
                <span className="text-xs font-extrabold text-slate-900 group-hover:text-indigo-600">{rec.category_name}</span>
                <span className="rounded-md bg-indigo-50 px-1.5 py-0.5 text-[10px] font-extrabold text-indigo-700">
                  {Math.round(rec.hybrid_score)}%
                </span>
              </div>
              <p className="text-[11px] text-slate-600 line-clamp-2 flex items-start gap-1">
                <Sparkles size={11} className="mt-0.5 shrink-0 text-amber-500" />
                <span>{rec.reasons[0]}</span>
              </p>
            </div>
            <span className="text-[11px] font-bold text-indigo-600 inline-flex items-center gap-1">
              Book now <ArrowRight size={11} />
            </span>
          </Link>
        ))}
      </div>
    </section>
  );
}
