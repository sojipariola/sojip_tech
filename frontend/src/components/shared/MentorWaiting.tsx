"use client";

import { useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

const mmss = (s: number) => `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;

/** What to tell someone who has been waiting `seconds`. Escalates honestly. */
export function waitMessage(seconds: number): string {
  if (seconds < 10) return "Usually 20–90 seconds on a computer without a GPU; a few seconds with one.";
  if (seconds < 45) return "Still working. The first question after a pause is slower while the model loads.";
  return "This is taking longer than usual. You can keep waiting or cancel and try again in a minute.";
}

/**
 * What people see while the AI Mentor thinks. On a machine without a GPU this
 * can take a minute or more, so it says so honestly, shows time passing, and
 * always offers a way out (Cancel) — a spinner with no end and no exit is what
 * makes an app feel frozen.
 */
export function MentorWaiting({ label, onCancel }: { label: string; onCancel: () => void }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const id = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(id);
  }, []);

  const message = waitMessage(seconds);

  return (
    <div className="space-y-3" role="status" aria-live="polite">
      <div className="flex items-center justify-between gap-2 text-sm text-slate-500">
        <span className="flex items-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin text-terracotta-600" />
          {label}
        </span>
        <span className="font-mono text-xs text-slate-400" aria-label={`${seconds} seconds elapsed`}>
          {mmss(seconds)}
        </span>
      </div>
      <p className="text-xs text-slate-500 leading-relaxed">{message}</p>
      <div className="space-y-2 pt-1">
        <div className="h-3 bg-slate-100 rounded animate-pulse" />
        <div className="h-3 bg-slate-100 rounded animate-pulse w-4/5" />
      </div>
      <button
        type="button"
        onClick={onCancel}
        className="text-sm font-medium text-slate-600 hover:text-slate-900 underline underline-offset-2"
      >
        Cancel
      </button>
    </div>
  );
}
