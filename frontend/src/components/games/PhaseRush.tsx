"use client";

import { useEffect, useRef, useState } from "react";
import { Trophy, Clock, CheckCircle2, XCircle, RotateCcw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  getPhaseRushQuestions,
  submitPhaseRush,
  type PhaseRushQuestion,
  type PhaseRushResult,
} from "@/lib/games-api";
import { phaseLabelLong } from "@/lib/phases";
import { ApiError } from "@/lib/api-client";

type Stage = "loading" | "playing" | "submitting" | "result" | "error";

export function PhaseRush({ phase, onFinished }: { phase: string; onFinished?: () => void }) {
  const [stage, setStage] = useState<Stage>("loading");
  const [error, setError] = useState<string | null>(null);
  const [questions, setQuestions] = useState<PhaseRushQuestion[]>([]);
  const [current, setCurrent] = useState(0);
  const [answers, setAnswers] = useState<number[]>([]);
  const [startedAt, setStartedAt] = useState<number | null>(null);
  const [result, setResult] = useState<PhaseRushResult | null>(null);
  // One answer per question even when a click lands twice before React re-renders
  // (a double-click could record two answers or submit the round twice).
  const answering = useRef(false);

  async function startRound() {
    setStage("loading");
    setError(null);
    setCurrent(0);
    setAnswers([]);
    setResult(null);
    answering.current = false;
    try {
      const round = await getPhaseRushQuestions(phase);
      setQuestions(round);
      setStartedAt(Date.now());
      setStage("playing");
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't load questions.");
      setStage("error");
    }
  }

  useEffect(() => {
    startRound();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [phase]);

  async function choose(optionIndex: number) {
    if (answering.current || answers.length !== current) return;
    answering.current = true;
    const next = [...answers, optionIndex];
    setAnswers(next);

    if (current + 1 < questions.length) {
      setCurrent(current + 1);
      // Let the next question render before accepting another click.
      setTimeout(() => { answering.current = false; }, 150);
      return;
    }

    // Last question — submit the round.
    setStage("submitting");
    const durationSeconds = startedAt
      ? Math.max(0, Math.round((Date.now() - startedAt) / 1000))
      : 0;
    try {
      const res = await submitPhaseRush(phase, {
        question_ids: questions.map((q) => q.id),
        answers: next,
        duration_seconds: durationSeconds,
        round_id: questions[0]?.round_id ?? null,
      });
      setResult(res);
      setStage("result");
      onFinished?.();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't submit your round.");
      setStage("error");
    }
  }

  if (stage === "loading") {
    return (
      <Card>
        <CardContent className="py-12 text-center text-slate-500">
          Loading round…
        </CardContent>
      </Card>
    );
  }

  if (stage === "error") {
    return (
      <Card>
        <CardContent className="py-12 text-center">
          <p className="text-slate-600 mb-4">{error}</p>
          <Button onClick={startRound} variant="outline">
            <RotateCcw className="w-4 h-4" />
            Try again
          </Button>
        </CardContent>
      </Card>
    );
  }

  if (stage === "result" && result) {
    const passed = result.correct_count === result.total_questions;
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Trophy className={passed ? "text-terracotta-500" : "text-slate-400"} />
            {result.score} points
          </CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <p className="text-slate-600">
            {result.correct_count} / {result.total_questions} correct in{" "}
            {result.duration_seconds}s
          </p>
          <ul className="space-y-3">
            {result.results.map((r) => {
              const q = questions.find((qq) => qq.id === r.question_id);
              return (
                <li
                  key={r.question_id}
                  className="rounded-lg border border-slate-200 p-3 text-sm"
                >
                  <div className="flex items-start gap-2">
                    {r.correct ? (
                      <CheckCircle2 className="w-4 h-4 text-green-600 mt-0.5 shrink-0" />
                    ) : (
                      <XCircle className="w-4 h-4 text-red-500 mt-0.5 shrink-0" />
                    )}
                    <div>
                      <p className="font-medium text-slate-800">{q?.prompt}</p>
                      {!r.correct && q && (
                        <p className="text-slate-500 mt-1">
                          Correct answer: {q.choices[r.correct_index]}
                        </p>
                      )}
                      <p className="text-slate-500 mt-1">{r.explanation}</p>
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
          <Button onClick={startRound}>
            <RotateCcw className="w-4 h-4" />
            Play again
          </Button>
        </CardContent>
      </Card>
    );
  }

  const question = questions[current];
  if (!question) return null;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle>Phase Rush — {phaseLabelLong(phase)}</CardTitle>
          <span className="inline-flex items-center gap-1 text-sm text-slate-500">
            <Clock className="w-4 h-4" />
            Question {current + 1} / {questions.length}
          </span>
        </div>
      </CardHeader>
      <CardContent className="space-y-3">
        <p className="text-lg font-medium text-slate-900">{question.prompt}</p>
        <div className="grid gap-2">
          {question.choices.map((choice, idx) => (
            <button
              key={`${question.id}-${idx}`}
              onClick={() => choose(idx)}
              disabled={stage === "submitting"}
              className="text-left rounded-lg border border-slate-200 px-4 py-3 text-sm
                         hover:border-terracotta-400 hover:bg-terracotta-50
                         disabled:opacity-50 transition"
            >
              {choice}
            </button>
          ))}
        </div>
        {stage === "submitting" && (
          <p className="text-sm text-slate-500">Scoring your round…</p>
        )}
      </CardContent>
    </Card>
  );
}
