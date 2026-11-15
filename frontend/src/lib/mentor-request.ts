import { apiFetch, pollAiJob } from "./api-client";

/**
 * Ceiling for the first request. A gate check now answers within a
 * moment: either with the finished result, or with a job id for the
 * slow AI part (see askMentor). The old 140s figure covered the AI
 * running *inside* this request; kept as a generous safety net.
 */
export const MENTOR_TIMEOUT_MS = 140_000;

export const MENTOR_TIMEOUT_MESSAGE =
  "The AI Mentor didn't answer in time. It may be busy or still warming up — " +
  "wait a minute and try again.";

type PendingJob = { job_id: string; status: "pending" };

function isPendingJob(x: unknown): x is PendingJob {
  return (
    typeof x === "object" &&
    x !== null &&
    "job_id" in x &&
    (x as { status?: string }).status === "pending"
  );
}

/**
 * POST to a gate-validation endpoint with a cancel signal.
 *
 * The rule-based part of a check is instant. When the AI also has to
 * weigh in, the server returns 202 + a job id instead of making this
 * request wait for it — we then poll that job for the same result
 * shape. Either way the caller just gets the finished result, and
 * cancelling (the signal aborting) works the same in both phases.
 */
export async function askMentor<T>(path: string, signal: AbortSignal): Promise<T> {
  const first = await apiFetch<T | PendingJob>(path, {
    method: "POST",
    signal,
    timeoutMs: MENTOR_TIMEOUT_MS,
    timeoutMessage: MENTOR_TIMEOUT_MESSAGE,
  });

  if (!isPendingJob(first)) return first as T;

  try {
    return await pollAiJob<T>(first.job_id, { isCancelled: () => signal.aborted });
  } catch (e) {
    // pollAiJob signals cancellation with a plain Error; callers (the
    // mentor panel) recognise a user cancel by its AbortError name.
    if (signal.aborted) throw new DOMException("Aborted", "AbortError");
    throw e;
  }
}
