import { ApiError, apiFetch, pollAiJob } from "./api-client";

export type AdvanceResult = {
  project_id: string;
  slug: string;
  previous_phase: string;
  current_phase: string;
  gate: { gate: string; passed: boolean; reason: string; ai_feedback: string | null };
};

/** Why the gate said no — exactly what the server reported. */
export type GateBlock = {
  gate: string;
  missing: string[];
  ai_feedback: string | null;
};

type Outcome =
  | { kind: "advanced"; result: AdvanceResult }
  | { kind: "blocked"; block: GateBlock }
  | { kind: "pending"; jobId: string };

async function advanceOnce(projectId: string): Promise<Outcome> {
  try {
    const r = await apiFetch<AdvanceResult | { job_id: string; status: string }>(
      `/projects/${projectId}/phase/advance`,
      { method: "POST" }
    );
    if ("job_id" in r) return { kind: "pending", jobId: r.job_id };
    return { kind: "advanced", result: r };
  } catch (e) {
    const body = e instanceof ApiError && e.status === 409 ? e.body : undefined;
    if (body && Array.isArray(body.missing)) {
      return {
        kind: "blocked",
        block: {
          gate: String(body.gate ?? ""),
          missing: body.missing as string[],
          ai_feedback: (body.ai_feedback as string | null) ?? null,
        },
      };
    }
    throw e;
  }
}

/**
 * Move a project to its next phase.
 *
 * Almost always instant. On the Idea gate the server may first need the
 * AI Mentor's verdict on the canvas as it stands: it answers with a job
 * instead of making us wait inside one request, we wait for that job,
 * then ask again — and this time it decides on the spot. The phase
 * change itself only ever happens in the server's own request.
 */
export async function advancePhase(
  projectId: string,
  options: { isCancelled?: () => boolean } = {}
): Promise<Exclude<Outcome, { kind: "pending" }>> {
  let outcome = await advanceOnce(projectId);
  if (outcome.kind === "pending") {
    await pollAiJob(outcome.jobId, { isCancelled: options.isCancelled });
    outcome = await advanceOnce(projectId);
    if (outcome.kind === "pending") {
      throw new ApiError(
        0,
        "Your work changed while the AI Mentor was checking it. Please try again."
      );
    }
  }
  return outcome;
}
