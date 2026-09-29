"use client";

import { useState } from "react";
import { Loader2, Lock, Unlock } from "lucide-react";

/**
 * Shown on any phase page whose artifact is locked for review.
 *
 * A locked artifact rejects every edit (the server answers 423), so
 * the page has to say up front that it's locked, why, and exactly what
 * to do about it — otherwise the first sign of a lock is a failed save.
 *
 * `onUnlock` should handle its own errors (toast etc.); this component
 * only tracks the in-flight state of the button.
 */
export function LockedBanner({
  artifactLabel,
  canUnlock,
  onUnlock,
}: {
  artifactLabel: string;
  canUnlock: boolean;
  onUnlock: () => Promise<void>;
}) {
  const [unlocking, setUnlocking] = useState(false);

  async function handleClick() {
    setUnlocking(true);
    try {
      await onUnlock();
    } finally {
      setUnlocking(false);
    }
  }

  return (
    <div
      role="status"
      className="rounded-xl border border-amber-200 bg-amber-50 px-4 py-3.5 text-amber-900"
    >
      <div className="flex items-start gap-3">
        <Lock className="w-4 h-4 mt-0.5 shrink-0 text-amber-700" />
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold">
            {artifactLabel} is locked for review
          </p>
          <p className="mt-1 text-sm text-amber-800 leading-relaxed">
            A locked {artifactLabel.toLowerCase()} can&rsquo;t be edited, so what
            is being reviewed stays exactly as reviewers saw it.
          </p>

          <div className="mt-3 rounded-lg bg-white/70 border border-amber-200 px-3 py-2.5">
            <p className="text-xs font-semibold uppercase tracking-wide text-amber-700 mb-1">
              How to unlock
            </p>
            {canUnlock ? (
              <p className="text-sm text-amber-900 leading-relaxed">
                Click <strong>Unlock to edit</strong> below. Nothing is lost
                &mdash; the {artifactLabel.toLowerCase()} stays exactly as it is
                now, and you can start editing right away.
              </p>
            ) : (
              <p className="text-sm text-amber-900 leading-relaxed">
                Only the project owner or a teacher can unlock this{" "}
                {artifactLabel.toLowerCase()}. Ask one of them to open this page
                and click <strong>Unlock to edit</strong>.
              </p>
            )}
          </div>

          {canUnlock && (
            <button
              onClick={handleClick}
              disabled={unlocking}
              className="mt-3 inline-flex items-center gap-1.5 rounded-lg bg-amber-700 px-3.5 py-2 text-sm font-medium text-white hover:bg-amber-800 transition disabled:opacity-60"
            >
              {unlocking ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Unlock className="w-4 h-4" />
              )}
              {unlocking ? "Unlocking…" : "Unlock to edit"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
