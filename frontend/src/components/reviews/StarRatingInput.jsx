import { Star } from "lucide-react";

const LABELS = { 1: "Poor", 2: "Fair", 3: "Good", 4: "Very Good", 5: "Excellent" };

export default function StarRatingInput({ label, hint, value, onChange, size = 22 }) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-line/70 bg-paper/60 px-3.5 py-2.5">
      <div>
        <p className="text-sm font-semibold text-ink">{label}</p>
        {hint && <p className="text-xs text-ink/55">{hint}</p>}
      </div>
      <div className="flex items-center gap-2">
        <div className="flex items-center gap-0.5" role="radiogroup" aria-label={label}>
          {[1, 2, 3, 4, 5].map((n) => (
            <button
              key={n}
              type="button"
              onClick={() => onChange(n)}
              aria-label={`${n} out of 5`}
              className="rounded p-0.5 transition-transform hover:scale-110"
            >
              <Star
                size={size}
                className={n <= value ? "fill-marigold text-marigold" : "text-line hover:text-marigold/60"}
              />
            </button>
          ))}
        </div>
        <span className="w-16 text-right text-xs font-semibold text-ink/70">{LABELS[value] ?? ""}</span>
      </div>
    </div>
  );
}
