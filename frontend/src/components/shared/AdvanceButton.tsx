"use client";

import { useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { ArrowRight } from "lucide-react";
import { toast } from "sonner";

import { GateModal } from "@/components/idea/GateModal";
import { Button } from "@/components/ui/button";
import { PHASE_LABEL_LONG, PHASE_ORDER, type PhaseId } from "@/lib/phases";
import { advancePhase, type GateBlock } from "@/lib/phase-advance-api";
import { useAuthStore } from "@/store/authStore";

interface Props {
  projectId: string;
  projectSlug: string;
  /** The phase the project is actually on. */
  currentPhase: string;
  /** The phase whose page this button is sitting on. */
  viewedPhase: PhaseId;
  /** Who owns the project; the owner and teachers/admins may advance it (as the server enforces). */
  ownerId: string;
}

/**
 * The one "move on to the next phase" control, used by every phase page.
 *
 * It only renders on the page of the phase the project is *currently*
 * in. That's deliberate: the server advances from the project's real
 * current phase, so a button sitting on some other phase's page would
 * advance a different gate than the one in front of the student.
 */
export function AdvanceButton({
  projectId,
  projectSlug,
  currentPhase,
  viewedPhase,
  ownerId,
}: Props) {
  const router = useRouter();
  const user = useAuthStore((s) => s.user);
  const canAdvance =
    !!user && (user.id === ownerId || user.role === "teacher" || user.role === "admin");
  const [busy, setBusy] = useState(false);
  const [block, setBlock] = useState<GateBlock | null>(null);
  const mountedRef = useRef(true);
  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  const next = PHASE_ORDER[PHASE_ORDER.indexOf(viewedPhase) + 1] as PhaseId | undefined;
  if (!canAdvance || currentPhase !== viewedPhase || !next) return null;

  async function handleClick() {
    if (!next) return;
    setBusy(true);
    try {
      const outcome = await advancePhase(projectId, {
        isCancelled: () => !mountedRef.current,
      });
      if (!mountedRef.current) return;
      if (outcome.kind === "blocked") {
        setBlock(outcome.block);
        return;
      }
      toast.success(`Moved on to ${PHASE_LABEL_LONG[next]}`);
      router.push(`/projects/${projectSlug}/${next}`);
    } catch (e) {
      // A poll only cancels when we unmounted, in which case there is nobody to tell.
      if (!mountedRef.current) return;
      toast.error("Couldn't move to the next phase", {
        description: e instanceof Error ? e.message : "Unknown error",
      });
    } finally {
      if (mountedRef.current) setBusy(false);
    }
  }

  return (
    <>
      <Button
        data-tour="advance"
        variant="dark"
        size="lg"
        onClick={handleClick}
        loading={busy}
      >
        {busy ? (
          <>Checking your work&hellip;</>
        ) : (
          <>
            Advance to {PHASE_LABEL_LONG[next]}
            <ArrowRight className="w-4 h-4" />
          </>
        )}
      </Button>

      <GateModal
        open={block !== null}
        onClose={() => setBlock(null)}
        currentPhaseName={PHASE_LABEL_LONG[viewedPhase]}
        nextPhaseName={PHASE_LABEL_LONG[next]}
        missing={block?.missing ?? []}
        aiFeedback={block?.ai_feedback}
      />
    </>
  );
}
