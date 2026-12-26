"use client";

/**
 * THE AI Mentor panel. Every phase uses this one component (`gate` picks the phase);
 * there is deliberately no per-phase copy. Change the mentor's look, wording,
 * waiting behaviour or result box here and it changes everywhere.
 * (scripts/check-components.js fails the build if a second one appears.)
 */

import { useEffect, useRef, useState } from "react";
import { Bot, Sparkles } from "lucide-react";

import { CLAUDE_DESKTOP_URL } from "@/lib/links";

import { Button } from "@/components/ui/button";
import { isAbortError, pollAiJob } from "@/lib/api-client";
import { askMentor } from "@/lib/mentor-request";
import { MentorWaiting } from "@/components/shared/MentorWaiting";
import type { PhaseId } from "@/lib/phases";

export type GateResult = {
  gate: string;
  passed: boolean;
  reason: string;
  missing: string[];
  ai_feedback: string | null;
  // Present only for gates where ai_feedback is purely decorative
  // (doesn't affect `passed`) and wasn't worth waiting for — the rest
  // of this result is already final; poll for this separately to
  // fill in ai_feedback once it's ready.
  ai_feedback_job_id?: string | null;
};

interface Props {
  projectId: string;
  gate: PhaseId;
  description?: string;
  onResult?: (result: GateResult) => void;
}

const DEFAULT_DESCRIPTIONS: Record<PhaseId, string> = {
  idea: "Your AI Mentor reads your canvas and asks a pointed question about the weakest part. Be ready to answer it.",
  plan: "Your AI Mentor reads your task graph and asks whether the durations, dependencies, and scope are realistic.",
  blueprint: "Your AI Mentor reads your system diagram and asks about the architecture gaps.",
  scaffold: "Your AI Mentor checks whether your scaffold matches your blueprint.",
  development: "Your AI Mentor reviews your latest commits against your blueprint.",
  deployment: "Your AI Mentor reviews your deployment plan and environment configuration.",
  maintenance: "Your AI Mentor reviews your retrospective and the state of the codebase.",
};

/** What the waiting screen says while the mentor reads each phase's work. */
const LOADING_LABELS: Record<PhaseId, string> = {
  idea: "Reading your canvas…",
  plan: "Reading your task graph…",
  blueprint: "Reading your system diagram…",
  scaffold: "Checking your scaffold…",
  development: "Reviewing your commits…",
  deployment: "Reviewing your deployment plan…",
  maintenance: "Reading your retrospective…",
};

export function AIMentorPanel({
  projectId,
  gate,
  description,
  onResult,
}: Props) {
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<GateResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  // Cancel button + navigating away both abort the request, so a hung mentor call
  // can't sit on one of the browser's few connections and stall the rest of the app.
  const abortRef = useRef<AbortController | null>(null);
  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
      abortRef.current?.abort();
    };
  }, []);
  function cancel() {
    abortRef.current?.abort();
  }

  async function run() {
    const controller = new AbortController();
    abortRef.current = controller;
    setLoading(true);
    setError(null);
    try {
      const res = await askMentor<GateResult>(
        `/projects/${projectId}/gates/${gate}/validate`,
        controller.signal
      );
      setResult(res);
      onResult?.(res);

      // Some gates return the (already-final) result immediately but
      // defer a purely decorative AI tip — fill it in quietly once
      // ready, without blocking or re-triggering the loading state.
      if (res.ai_feedback_job_id) {
        pollAiJob<{ tip: string | null }>(res.ai_feedback_job_id, {
          isCancelled: () => !mountedRef.current,
        })
          .then((tipResult) => {
            if (!mountedRef.current || !tipResult.tip) return;
            setResult((prev) =>
              prev ? { ...prev, ai_feedback: tipResult.tip } : prev
            );
          })
          .catch(() => {
            // Decorative only — silently drop, same as the tip never
            // being available in the original synchronous behavior.
          });
      }
    } catch (e) {
      if (isAbortError(e)) {
        setError("Cancelled. Ask again whenever you like.");
        return;
      }
      // 501 = gate not implemented yet for this phase
      if (
        e &&
        typeof e === "object" &&
        "status" in e &&
        (e as { status: number }).status === 501
      ) {
        setResult({
          gate,
          passed: false,
          reason: "Gate not yet implemented",
          missing: [`The ${gate} gate is coming soon.`],
          ai_feedback: null,
        });
      } else {
        setError(
          e instanceof Error
            ? e.message
            : "The AI Mentor could not be reached. Please try again."
        );
      }
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="bg-white border border-slate-200 rounded-xl p-5">
      <div className="flex items-center gap-2 mb-3">
        <Bot className="w-4 h-4 text-terracotta-600" />
        <h3 className="text-sm font-semibold text-slate-900">AI Mentor</h3>
      </div>

      {!result && !loading && !error && (
        <>
          <p className="text-sm text-slate-500 mb-4 leading-relaxed">
            {description || DEFAULT_DESCRIPTIONS[gate]}
          </p>
          <Button type="button" onClick={run} className="w-full">
            <Sparkles className="w-4 h-4" />
            Ask the AI Mentor
          </Button>
        </>
      )}

      {loading && <MentorWaiting label={LOADING_LABELS[gate]} onCancel={cancel} />}

      {error && (
        <div className="space-y-3">
          <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2.5 text-sm text-red-700">
            {error}
          </div>
          <Button type="button" variant="link" size="inline" onClick={run}>
            Try again
          </Button>
        </div>
      )}

      {result && !loading && (
        <div className="space-y-3">
          <div
            className={
              result.passed
                ? "rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2.5"
                : "rounded-lg bg-amber-50 border border-amber-200 px-3 py-2.5"
            }
          >
            <div
              className={
                result.passed
                  ? "text-emerald-700 text-xs font-semibold uppercase tracking-wide"
                  : "text-amber-800 text-xs font-semibold uppercase tracking-wide"
              }
            >
              {result.passed ? "Approved" : "Follow-up needed"}
            </div>
            {result.ai_feedback && (
              <p
                className={
                  result.passed
                    ? "mt-2 text-sm text-emerald-900 leading-relaxed"
                    : "mt-2 text-sm text-amber-900 leading-relaxed"
                }
              >
                {result.ai_feedback}
              </p>
            )}
            {result.missing.length > 0 && (
              <ul className="mt-2 space-y-1">
                {result.missing.map((m, i) => (
                  <li key={i} className="text-xs text-amber-800">
                    · {m}
                  </li>
                ))}
              </ul>
            )}
          </div>

          <Button type="button" variant="link" size="inline" onClick={run}>
            Ask again
          </Button>
        </div>
      )}

      <p className="mt-4 pt-3 border-t border-slate-100 text-xs text-slate-400">
        Want an AI assistant of your own?{" "}
        <a
          href={CLAUDE_DESKTOP_URL}
          target="_blank"
          rel="noopener noreferrer"
          className="text-slate-500 underline hover:text-slate-700"
        >
          Get Claude for desktop ↗
        </a>
      </p>
    </div>
  );
}
