import React, { useEffect, useState } from "react";
import { useParams, Link } from "react-router-dom";
import { 
  MapPin, 
  ArrowLeft, 
  Calendar, 
  Clock, 
  Wrench, 
  CheckCircle2,
  ArrowRight
} from "lucide-react";
import api, { errorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import { Rating, VerifiedBadges, taka, Alert } from "../components/ui";
import ProviderReviewsSection from "../components/reviews/ProviderReviewsSection";

const DAY_LABELS = {
  sat: "Saturday",
  sun: "Sunday",
  mon: "Monday",
  tue: "Tuesday",
  wed: "Wednesday",
  thu: "Thursday",
  fri: "Friday"
};

const CATEGORY_LABEL_MAP = {
  ac: "AC Repair & Servicing",
  electric: "Electrical & Wiring",
  plumbing: "Plumbing & Sanitary",
  cleaning: "Deep Cleaning & Maid",
  carpentry: "Carpentry & Furniture",
  pest: "Pest Control & Fumigation",
  appliance: "Home Appliance Repair"
};

export default function ProviderPublicProfile() {
  const { id } = useParams();
  const { user } = useAuth();
  const [provider, setProvider] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError("");

    api.get(`/services/providers/${id}`)
      .then(({ data }) => {
        if (!cancelled && data) setProvider(data);
      })
      .catch(() => {
        api.get("/services/providers")
          .then(({ data }) => {
            if (cancelled) return;
            const items = data.items || data || [];
            const match = items.find((p) => String(p.id) === String(id));
            if (match) setProvider(match);
            else setError("Provider profile could not be found.");
          })
          .catch((err) => {
            if (!cancelled) setError(errorMessage(err) || "Failed to load provider profile.");
          });
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => { cancelled = true; };
  }, [id]);

  let cachedDraft = {};
  try {
    cachedDraft = JSON.parse(localStorage.getItem("provider_draft_profile") || "{}");
  } catch (e) {}

  const displayName = provider?.headline || provider?.business_name || cachedDraft.headline || provider?.full_name || "Specialist";
  const experienceYears = provider?.years_of_experience || provider?.years_experience || cachedDraft.years_of_experience || 5;
  const workingDays = Array.isArray(provider?.working_days) && provider.working_days.length > 0
    ? provider.working_days
    : (cachedDraft.working_days || ["sat", "sun", "mon", "tue", "wed", "thu"]);

  if (loading) {
    return (
      <div className="min-h-[60vh] flex flex-col items-center justify-center gap-3">
        <div className="w-8 h-8 border-3 border-indigo-600 border-t-transparent rounded-full animate-spin"></div>
        <p className="text-xs font-semibold text-slate-500">Loading specialist details...</p>
      </div>
    );
  }

  if (error || !provider) {
    return (
      <main className="max-w-xl mx-auto px-4 py-16 text-center space-y-4">
        <Alert kind="error">{error || "Provider profile not found."}</Alert>
        <Link to="/" className="inline-flex items-center gap-2 btn-ghost text-xs">
          <ArrowLeft size={14} /> Back to Search
        </Link>
      </main>
    );
  }

  // FIXED: Dynamic real service names mapping from selected categories or database
  let specialties = [];
  const catMap = JSON.parse(localStorage.getItem("provider_selected_categories_map") || "{}");
  const assignedCats = catMap[provider.headline] || provider.categories || cachedDraft.categories || [];

  if (Array.isArray(assignedCats) && assignedCats.length > 0) {
    specialties = assignedCats.map((k) => CATEGORY_LABEL_MAP[k] || k);
  } else if (Array.isArray(provider.specialties) && provider.specialties.length > 0) {
    specialties = provider.specialties.map((s) => (typeof s === "object" ? s.name || s.category?.name || "" : s)).filter(Boolean);
  } else if (Array.isArray(provider.services) && provider.services.length > 0) {
    specialties = provider.services.map((s) => (typeof s === "object" ? s.name : s)).filter(Boolean);
  }

  // If still empty, infer from bio/headline or fallback cleanly
  if (specialties.length === 0) {
    const text = `${provider.headline || ""} ${provider.bio || ""}`.toLowerCase();
    if (text.includes("ac") || text.includes("air")) specialties.push("AC Repair & Servicing");
    if (text.includes("cockroach") || text.includes("pest")) specialties.push("Pest Control & Fumigation");
    if (text.includes("electric")) specialties.push("Electrical & Wiring");
    if (specialties.length === 0) specialties.push("AC Repair & Servicing");
  }

  // Areas mapping
  let areas = [];
  if (Array.isArray(provider.areas) && provider.areas.length > 0) {
    areas = provider.areas.map((a) => (typeof a === "object" ? a.area || a.name : a)).filter(Boolean);
  } else if (Array.isArray(cachedDraft.areas) && cachedDraft.areas.length > 0) {
    areas = cachedDraft.areas;
  } else {
    areas = ["Dhanmondi", "Gulshan-1", "Banani", "Uttara", "Mirpur"];
  }

  return (
    <div className="min-h-screen bg-slate-100/70 pb-20 font-sans">
      <div className="bg-white border-b border-slate-200">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 py-3.5 flex items-center justify-between">
          <Link to="/" className="inline-flex items-center gap-2 text-xs font-bold text-slate-600 hover:text-indigo-600 transition-colors">
            <ArrowLeft size={15} /> Back to Search
          </Link>
          <span className="text-xs font-semibold text-slate-400">
            Provider #{provider.id}
          </span>
        </div>
      </div>

      <main className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 pt-8">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          
          <div className="lg:col-span-2 space-y-6">
            <div className="rounded-2xl border border-slate-200/90 bg-white p-6 sm:p-8 shadow-xs space-y-5">
              <div className="flex items-start gap-4">
                <div className="w-16 h-16 rounded-2xl bg-gradient-to-tr from-indigo-600 to-violet-600 flex items-center justify-center text-white font-extrabold text-xl shadow-sm shrink-0">
                  {displayName.slice(0, 2).toUpperCase()}
                </div>
                <div className="min-w-0 flex-1">
                  <h1 className="text-2xl font-black text-slate-900 tracking-tight">
                    {displayName}
                  </h1>
                  <p className="text-xs font-semibold text-indigo-600 mt-0.5">
                    Lead Technician: {provider.full_name}
                  </p>
                  <div className="mt-3 flex flex-wrap items-center gap-3">
                    <Rating value={provider.avg_rating} count={provider.rating_count} />
                    <span className="text-slate-300">•</span>
                    <span className="text-xs text-slate-700 font-bold bg-slate-100 px-2.5 py-0.5 rounded-md">
                      {experienceYears} Years Experience
                    </span>
                  </div>
                </div>
              </div>

              <div className="pt-5 border-t border-slate-100">
                <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2">
                  Company Bio & Warranty Guarantee
                </h3>
                <p className="text-sm text-slate-700 leading-relaxed whitespace-pre-line">
                  {provider.bio || cachedDraft.bio || "Certified home service specialist equipped with professional equipment and providing full service warranty across Dhaka."}
                </p>
              </div>
            </div>

            {/* Real Services Offered */}
            <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs space-y-3">
              <div className="flex items-center gap-2 pb-2 text-slate-900 font-bold text-sm">
                <Wrench size={17} className="text-indigo-600" />
                <span>Certified Services Offered</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {specialties.map((s) => (
                  <span key={s} className="px-3.5 py-1.5 rounded-xl bg-indigo-50 border border-indigo-200/70 text-indigo-950 text-xs font-bold flex items-center gap-1.5">
                    <CheckCircle2 size={13} className="text-indigo-600" /> {s}
                  </span>
                ))}
              </div>
            </div>

            {/* Coverage Locations */}
            <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs space-y-3">
              <div className="flex items-center gap-2 pb-2 text-slate-900 font-bold text-sm">
                <MapPin size={17} className="text-emerald-600" />
                <span>Service Coverage Locations</span>
              </div>
              <div className="flex flex-wrap gap-2">
                {areas.map((a) => (
                  <span key={a} className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-xl bg-slate-50 border border-slate-200 text-slate-800 text-xs font-semibold">
                    <MapPin size={12} className="text-emerald-600" /> {a}
                  </span>
                ))}
              </div>
            </div>

            {/* Module 3 [Farhan]: Verified Customer Reviews */}
            <ProviderReviewsSection providerId={provider.id} />
          </div>

          <div className="space-y-6">
            <div className="rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs space-y-5">
              <div className="border-b border-slate-100 pb-4">
                <span className="text-xs font-bold uppercase tracking-wider text-slate-400">Standard Pricing</span>
                <div className="mt-1 flex items-baseline gap-1">
                  <span className="text-3xl font-extrabold text-slate-900 tracking-tight">
                    {taka(provider.base_hourly_rate || cachedDraft.base_hourly_rate || 2000)}
                  </span>
                  <span className="text-xs text-slate-500 font-medium">/ hour</span>
                </div>
                <p className="text-xs text-slate-500 mt-1">
                  Minimum visit charge: {taka(provider.min_fixed_rate || cachedDraft.min_fixed_rate || 500)}
                </p>
              </div>

              <div>
                <span className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2 block flex items-center gap-1.5">
                  <Calendar size={13} /> Weekly Available Days
                </span>
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(DAY_LABELS).map(([key, label]) => {
                    const active = workingDays.includes(key);
                    return (
                      <span
                        key={key}
                        className={`px-2.5 py-1 rounded-lg text-[11px] font-bold ${
                          active
                            ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                            : "bg-slate-50 text-slate-400 line-through opacity-40"
                        }`}
                      >
                        {label.slice(0, 3)}
                      </span>
                    );
                  })}
                </div>
                <p className="text-[11px] text-slate-500 font-medium mt-2 flex items-center gap-1">
                  <Clock size={12} /> Shift: {provider.start_time || cachedDraft.start_time || "09:00"} - {provider.end_time || cachedDraft.end_time || "20:00"}
                </p>
              </div>

              <div>
                <span className="text-xs font-bold uppercase tracking-wider text-slate-400 mb-2 block">
                  Security Check
                </span>
                <VerifiedBadges contact={provider.is_contact_verified} credential={provider.is_credential_verified} />
              </div>

              {(!user || user.role === "customer") && (
                <Link
                  to={`/book/${provider.id}`}
                  className="w-full py-3.5 rounded-xl bg-indigo-600 hover:bg-indigo-700 text-white font-bold text-sm shadow-md shadow-indigo-600/25 active:scale-95 transition-all flex items-center justify-center gap-2"
                >
                  <span>Book this technician</span>
                  <ArrowRight size={16} />
                </Link>
              )}
            </div>
          </div>

        </div>
      </main>
    </div>
  );
}
