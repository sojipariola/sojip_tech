"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Check,
  ChevronRight,
  Clock,
  Gamepad2,
  Loader2,
  RotateCcw,
  Sparkles,
  Trophy,
  X,
} from "lucide-react";
import clsx from "clsx";

import {
  GameQuestion,
  GameScore,
  getPhaseRushQuestions,
  submitPhaseRush,
} from "@/lib/games-api";

type Mode = "loading" | "playing" | "submitting" | "results" | "error";

interface Props {
  phase: string;
  phaseLabel: string;
}

export function PhaseRushPlayer({ phase, phaseLabel }: Props) {
  const [mode, setMode] = useState<Mode>("loading");
  const [questions, setQuestions] = useState<GameQuestion[]>([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [answers, setAnswers] = useState<(number | null)[]>([]);
  const [score, setScore] = useState<GameScore | null>(null);
  const [error, setError] = useState<string | null>(null);

  const startedAtRef = useRef<number>(0);

  // ─── Load questions ───
  const load = useCallback(async () => {
    setMode("loading");
    setError(null);
    setCurrentIndex(0);
    setScore(null);
    try {
      const qs = await getPhaseRushQuestions(phase);
      if (qs.length === 0) {
        setError("No questions available for this phase yet.");
        setMode("error");
        return;
      }
      setQuestions(qs);
      setAnswers(new Array(qs.length).fill(null));
      setMode("playing");
      startedAtRef.current = Date.now();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not load game.");
      setMode("error");
    }
  }, [phase]);

  useEffect(() => {
    load();
  }, [load]);

  // ─── Answer one question ───
  function choose(choiceIndex: number) {
    if (mode !== "playing") return;
    const next = [...answers];
    next[currentIndex] = choiceIndex;
    setAnswers(next);

    if (currentIndex < questions.length - 1) {
      // Move to the next question immediately — the answer is recorded.
      setTimeout(() => setCurrentIndex((i) => i + 1), 150);
    } else {
      // Last question — submit.
      submit(next);
    }
  }

  // ─── Submit ───
  async function submit(finalAnswers: (number | null)[]) {
    setMode("submitting");
    const durationSeconds = Math.max(
      1,
      Math.round((Date.now() - startedAtRef.current) / 1000)
    );
    try {
      const result = await submitPhaseRush(phase, {
        question_ids: questions.map((q) => q.id),
        answers: finalAnswers.map((a) => a ?? 0),
        duration_seconds: durationSeconds,
      });
      setScore(result);
      setMode("results");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Could not submit answers.");
      setMode("error");
    }
  }

  // ─── Render ───
  if (mode === "loading") {
    return (
      <div className="p-5 flex items-center justify-center py-16">
        <Loader2 className="w-5 h-5 animate-spin text-rose-500" />
      </div>
    );
  }

  if (mode === "error") {
    return (
      <div className="p-5">
        <div className="bg-rose-50 border border-rose-200 rounded-xl p-5">
          <div className="flex items-start gap-3">
            <AlertTriangle className="w-5 h-5 text-rose-600 shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-rose-900 mb-1">
                Couldn't start the game
              </p>
              <p className="text-xs text-rose-700 leading-relaxed">
                {error}
              </p>
              <button
                onClick={load}
                className="mt-3 inline-flex items-center gap-1.5 text-xs font-medium text-rose-800 hover:text-rose-900"
              >
                <RotateCcw className="w-3 h-3" />
                Try again
              </button>
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (mode === "submitting") {
    return (
      <div className="p-5 flex flex-col items-center justify-center py-16 gap-3">
        <Loader2 className="w-5 h-5 animate-spin text-rose-500" />
        <p className="text-xs text-slate-500">Scoring your answers…</p>
      </div>
    );
  }

  if (mode === "results" && score) {
    return <Results score={score} phaseLabel={phaseLabel} onReplay={load} />;
  }

  // ─── Playing ───
  const q = questions[currentIndex];
  const progress = ((currentIndex + 1) / questions.length) * 100;
  const chosen = answers[currentIndex];

  return (
    <div className="p-5">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <Gamepad2 className="w-4 h-4 text-rose-500" />
          <span className="text-xs font-semibold uppercase tracking-wide text-rose-700">
            Phase Rush · {phaseLabel}
          </span>
        </div>
        <span className="text-xs text-slate-400 font-mono">
          {currentIndex + 1} / {questions.length}
        </span>
      </div>

      {/* Progress bar */}
      <div className="h-1 bg-slate-100 rounded-full overflow-hidden mb-5">
        <div
          className="h-full bg-rose-400 transition-all duration-300"
          style={{ width: `${progress}%` }}
        />
      </div>

      {/* Question */}
      <div className="mb-5">
        <p className="text-sm font-semibold text-slate-900 leading-relaxed mb-4">
          {q.prompt}
        </p>

        <div className="space-y-2">
          {q.choices.map((choice, i) => {
            const isChosen = chosen === i;
            return (
              <button
                key={i}
                onClick={() => choose(i)}
                disabled={chosen !== null}
                className={clsx(
                  "w-full text-left px-4 py-3 rounded-lg border-2 transition text-sm leading-snug",
                  isChosen
                    ? "border-rose-400 bg-rose-50 text-rose-900"
                    : "border-slate-200 bg-white text-slate-700 hover:border-slate-300 hover:bg-slate-50"
                )}
              >
                <div className="flex items-start gap-3">
                  <span
                    className={clsx(
                      "shrink-0 w-6 h-6 rounded-full text-[11px] font-semibold flex items-center justify-center mt-0.5",
                      isChosen
                        ? "bg-rose-400 text-white"
                        : "bg-slate-100 text-slate-500"
                    )}
                  >
                    {String.fromCharCode(65 + i)}
                  </span>
                  <span className="flex-1">{choice}</span>
                </div>
              </button>
            );
          })}
        </div>
      </div>

      <p className="text-[11px] text-slate-400 italic">
        No timer. Take the moment you need.
      </p>
    </div>
  );
}

// ─── Results ─────────────────────────────────────────────

function Results({
  score,
  phaseLabel,
  onReplay,
}: {
  score: GameScore;
  phaseLabel: string;
  onReplay: () => void;
}) {
  const percent =
    score.total_questions > 0
      ? Math.round((score.correct_count / score.total_questions) * 100)
      : 0;

  const headline =
    percent === 100
      ? "Perfect run."
      : percent >= 67
      ? "Nicely done."
      : percent >= 34
      ? "Not bad — review the misses below."
      : "Worth another look.";

  const headlineColor =
    percent === 100
      ? "text-emerald-700"
      : percent >= 67
      ? "text-emerald-700"
      : percent >= 34
      ? "text-amber-700"
      : "text-rose-700";

  return (
    <div className="p-5">
      {/* Score card */}
      <div
        className={clsx(
          "rounded-xl border-2 p-5 mb-5",
          percent >= 67
            ? "bg-emerald-50 border-emerald-200"
            : percent >= 34
            ? "bg-amber-50 border-amber-200"
            : "bg-rose-50 border-rose-200"
        )}
      >
        <div className="flex items-center justify-between mb-3">
          <div className="flex items-center gap-2">
            <Trophy
              className={clsx("w-5 h-5", headlineColor)}
            />
            <span
              className={clsx(
                "text-xs font-semibold uppercase tracking-wide",
                headlineColor
              )}
            >
              {phaseLabel} complete
            </span>
          </div>
          <span className="text-xs text-slate-500 inline-flex items-center gap-1">
            <Clock className="w-3 h-3" />
            {score.duration_seconds}s
          </span>
        </div>

        <div className="flex items-baseline gap-3 mb-1">
          <span className="text-3xl font-bold text-slate-900">
            {score.score}
          </span>
          <span className="text-sm text-slate-500">points</span>
        </div>

        <p className={clsx("text-sm font-medium", headlineColor)}>
          {headline}
        </p>
        <p className="text-xs text-slate-500 mt-1">
          {score.correct_count} of {score.total_questions} correct
        </p>
      </div>

      {/* Per-question breakdown */}
      <div className="mb-5">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-slate-400 mb-3">
          Question breakdown
        </h3>
        <ul className="space-y-2">
          {score.results.map((r, i) => (
            <li
              key={r.question_id}
              className={clsx(
                "rounded-lg border p-3",
                r.correct
                  ? "bg-emerald-50/60 border-emerald-200"
                  : "bg-rose-50/60 border-rose-200"
              )}
            >
              <div className="flex items-start gap-2 mb-1.5">
                {r.correct ? (
                  <Check
                    className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5"
                    strokeWidth={3}
                  />
                ) : (
                  <X
                    className="w-3.5 h-3.5 text-rose-600 shrink-0 mt-0.5"
                    strokeWidth={3}
                  />
                )}
                <span className="text-xs font-semibold text-slate-700">
                  Q{i + 1}
                </span>
              </div>
              <p className="text-xs text-slate-700 leading-relaxed ml-5">
                {r.explanation}
              </p>
            </li>
          ))}
        </ul>
      </div>

      <button
        onClick={onReplay}
        className="w-full inline-flex items-center justify-center gap-2 bg-slate-900 text-white px-4 py-2.5 rounded-lg text-sm font-medium hover:bg-slate-800 transition"
      >
        <RotateCcw className="w-4 h-4" />
        Play again
      </button>
    </div>
  );
}
