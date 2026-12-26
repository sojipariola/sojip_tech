"use client";

import { useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { Trophy } from "lucide-react";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { PhaseRush } from "@/components/games/PhaseRush";
import { PhaseRushLeaderboard } from "@/components/games/PhaseRushLeaderboard";
import { isPhase, phaseLabelLong } from "@/lib/phases";

export default function PhaseRushPage() {
  const params = useParams<{ phase: string }>();
  const phase = params.phase;
  const [scoresVersion, setScoresVersion] = useState(0);

  if (!isPhase(phase)) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <div className="text-center">
          <p className="text-slate-600 mb-4">Unknown phase &ldquo;{phase}&rdquo;.</p>
          <Link
            href="/dashboard"
            className="text-terracotta-600 hover:text-terracotta-700 font-medium text-sm"
          >
            Back to dashboard
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-2xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <span className="text-sm text-slate-500">Phase Rush</span>
        </div>
      </header>

      <main className="max-w-2xl mx-auto px-6 py-12">
        <div className="mb-8">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900">
            Phase Rush — {phaseLabelLong(phase)}
          </h1>
          <p className="mt-2 text-slate-500">
            A quick round on what actually gets checked at the {phaseLabelLong(phase)}{" "}
            gate. Speed counts, but a fast wrong answer scores less than a
            slow right one.
          </p>
        </div>

        <PhaseRush phase={phase} onFinished={() => setScoresVersion((v) => v + 1)} />

        <section className="mt-8 bg-white border border-slate-200 rounded-xl p-5" aria-labelledby="leaderboard-title">
          <h2 id="leaderboard-title" className="flex items-center gap-2 text-sm font-semibold text-slate-900 mb-2">
            <Trophy className="w-4 h-4 text-amber-500" aria-hidden="true" />
            Top scores in your institution · {phaseLabelLong(phase)}
          </h2>
          <PhaseRushLeaderboard phase={phase} refreshKey={scoresVersion} />
        </section>
      </main>
    </div>
  );
}
