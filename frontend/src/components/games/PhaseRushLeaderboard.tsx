"use client";

import { useEffect, useState } from "react";
import { Loader2, Trophy } from "lucide-react";
import clsx from "clsx";

import { LeaderboardEntry, getLeaderboard } from "@/lib/games-api";

interface Props {
  phase: string;
  /** Re-fetch when this changes (e.g., after a submit). */
  refreshKey?: number;
}

export function PhaseRushLeaderboard({ phase, refreshKey }: Props) {
  const [entries, setEntries] = useState<LeaderboardEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    getLeaderboard(phase)
      .then((e) => {
        if (!cancelled) setEntries(e);
      })
      .catch(() => {
        if (!cancelled) setEntries([]);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [phase, refreshKey]);

  if (loading) {
    return (
      <div className="flex items-center justify-center py-6">
        <Loader2 className="w-4 h-4 animate-spin text-slate-400" />
      </div>
    );
  }

  if (entries.length === 0) {
    return (
      <p className="text-xs text-slate-400 italic text-center py-4">
        No scores yet. Yours could be the first.
      </p>
    );
  }

  return (
    <ul className="divide-y divide-slate-100">
      {entries.slice(0, 5).map((e, i) => {
        const medal =
          i === 0 ? "🥇" : i === 1 ? "🥈" : i === 2 ? "🥉" : null;
        return (
          <li
            key={`${e.user_id}-${e.created_at}`}
            className="flex items-center gap-3 py-2.5"
          >
            <span
              className={clsx(
                "shrink-0 w-6 h-6 rounded-full text-[11px] font-semibold flex items-center justify-center",
                i === 0
                  ? "bg-amber-100 text-amber-800"
                  : i === 1
                  ? "bg-slate-200 text-slate-700"
                  : i === 2
                  ? "bg-orange-100 text-orange-800"
                  : "bg-slate-50 text-slate-500"
              )}
            >
              {medal || i + 1}
            </span>
            <span className="flex-1 text-xs font-medium text-slate-800 truncate">
              {e.user_name}
            </span>
            <span className="text-xs font-semibold text-slate-900 tabular-nums">
              {e.score}
            </span>
          </li>
        );
      })}
    </ul>
  );
}
