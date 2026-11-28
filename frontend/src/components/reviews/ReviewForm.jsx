import { useState } from "react";
import { CheckCircle2, MessageSquare, Star } from "lucide-react";
import api, { errorMessage } from "../../api/client";
import { Alert } from "../ui";
import StarRatingInput from "./StarRatingInput";
import { fmtDateTime } from "../../utils/format";

export default function ReviewForm({ bookingId, providerName, existingReview, onSubmitted }) {
  const [punctuality, setPunctuality] = useState(5);
  const [technical, setTechnical] = useState(5);
  const [professionalism, setProfessionalism] = useState(5);
  const [overall, setOverall] = useState(5);
  const [manualOverall, setManualOverall] = useState(false);
  const [comment, setComment] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  if (existingReview) {
    return (
      <section className="panel space-y-3 border-emerald-200 bg-emerald-50/40">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="flex items-center gap-2 text-lg font-semibold text-emerald-900">
            <CheckCircle2 size={18} className="text-emerald-600" /> Your review
          </h2>
          <span className="inline-flex items-center gap-1 rounded-full bg-white px-3 py-1 text-sm font-bold text-ink ring-1 ring-line">
            <Star size={14} className="fill-marigold text-marigold" /> {existingReview.rating}.0 / 5
          </span>
        </div>

        <div className="grid grid-cols-3 gap-2 text-center text-xs">
          {[
            ["Punctuality", existingReview.punctuality_rating],
            ["Technical Skill", existingReview.technical_skill_rating],
            ["Professionalism", existingReview.professionalism_rating],
          ].map(([lbl, val]) => (
            <div key={lbl} className="rounded-lg bg-white p-2 ring-1 ring-line/60">
              <p className="text-ink/55">{lbl}</p>
              <p className="mt-0.5 font-display text-base font-bold text-ink">{val} ★</p>
            </div>
          ))}
        </div>

        {existingReview.comment && (
          <p className="rounded-lg bg-white px-3.5 py-2.5 text-sm text-ink/85 ring-1 ring-line/60">
            “{existingReview.comment}”
          </p>
        )}

        {existingReview.provider_reply && (
          <div className="rounded-lg border-l-4 border-lagoon bg-lagoon-tint/40 px-3.5 py-2.5 text-sm">
            <p className="text-xs font-semibold text-lagoon-dark">Reply from {existingReview.provider_name}</p>
            <p className="mt-0.5 text-ink/85">{existingReview.provider_reply}</p>
          </div>
        )}
        <p className="text-xs text-ink/45">Submitted {fmtDateTime(existingReview.created_at)}</p>
      </section>
    );
  }

  const updateSub = (setter, otherA, otherB) => (val) => {
    setter(val);
    if (!manualOverall) {
      setOverall(Math.max(1, Math.min(5, Math.round((val + otherA + otherB) / 3))));
    }
  };

  const submit = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const { data } = await api.post("/reviews", {
        booking_id: bookingId,
        rating: overall,
        punctuality_rating: punctuality,
        technical_skill_rating: technical,
        professionalism_rating: professionalism,
        comment: comment.trim() || null,
      });
      onSubmitted?.(data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <form onSubmit={submit} className="panel space-y-4 border-lagoon/30">
      <div>
        <h2 className="flex items-center gap-2 text-lg font-semibold">
          <MessageSquare size={18} className="text-lagoon" /> Rate {providerName}
        </h2>
        <p className="text-sm text-ink/60">
          Share your experience on punctuality, technical workmanship, and professionalism.
        </p>
      </div>

      <Alert>{error}</Alert>

      <div className="space-y-2.5">
        <StarRatingInput
          label="Punctuality"
          hint="Arrived on time within the locked slot window"
          value={punctuality}
          onChange={updateSub(setPunctuality, technical, professionalism)}
        />
        <StarRatingInput
          label="Technical Skill"
          hint="Diagnosis accuracy, repair quality & clean execution"
          value={technical}
          onChange={updateSub(setTechnical, punctuality, professionalism)}
        />
        <StarRatingInput
          label="Behavioral Professionalism"
          hint="Communication, courtesy, safety & workspace tidiness"
          value={professionalism}
          onChange={updateSub(setProfessionalism, punctuality, technical)}
        />
        <StarRatingInput
          label="Overall Experience"
          hint="Your overall rating for this completed job"
          value={overall}
          onChange={(v) => { setManualOverall(true); setOverall(v); }}
        />
      </div>

      <div>
        <label className="label" htmlFor="rev-comment">Written feedback (optional)</label>
        <textarea
          id="rev-comment"
          className="input"
          rows={3}
          maxLength={1500}
          value={comment}
          onChange={(e) => setComment(e.target.value)}
          placeholder="Tell other homeowners what went well or could be improved..."
        />
      </div>

      <button className="btn-primary" disabled={busy}>
        <Star size={16} /> {busy ? "Submitting review…" : "Submit rating & review"}
      </button>
    </form>
  );
}
