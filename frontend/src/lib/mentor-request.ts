import { apiFetch } from "./api-client";

/**
 * How long the browser waits for the AI Mentor before giving up. The server
 * gives one model call up to 120s (AI_TIMEOUT_SECONDS) plus up to 10s waiting
 * for a free slot, so 140s is "the server has surely finished or failed".
 */
export const MENTOR_TIMEOUT_MS = 140_000;

export const MENTOR_TIMEOUT_MESSAGE =
  "The AI Mentor didn't answer in time. It may be busy or still warming up — " +
  "wait a minute and try again.";

/** POST to a gate-validation endpoint with a hard ceiling and a cancel signal. */
export function askMentor<T>(path: string, signal: AbortSignal) {
  return apiFetch<T>(path, {
    method: "POST",
    signal,
    timeoutMs: MENTOR_TIMEOUT_MS,
    timeoutMessage: MENTOR_TIMEOUT_MESSAGE,
  });
}
