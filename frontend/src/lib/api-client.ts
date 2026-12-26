const API_URL =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020/api/v1";

const TOKEN_KEY = "sojip_token";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token: string): void {
  if (typeof window === "undefined") return;
  localStorage.setItem(TOKEN_KEY, token);
}

export function clearToken(): void {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  status: number;
  detail: string;
  /** Machine-readable reason when the server gave one (see BLOCK_CODES). */
  code?: string;
  /** Where someone who is blocked can get help (the server's SUPPORT_EMAIL), if configured. */
  supportEmail?: string | null;
  /**
   * The server's `detail` when it was a structured object rather than a
   * sentence (e.g. a gate refusal listing what's missing). `detail`
   * itself is unchanged; this only adds a typed way to reach the object.
   */
  body?: Record<string, unknown>;
  constructor(
    status: number,
    detail: string,
    extra: { code?: string; supportEmail?: string | null; body?: Record<string, unknown> } = {}
  ) {
    super(detail);
    this.status = status;
    this.detail = detail;
    this.code = extra.code;
    this.supportEmail = extra.supportEmail;
    this.body = extra.body;
  }
}

/**
 * Reasons the server refuses someone who HAS proved who they are (403 + `code`).
 * Unlike a wrong password or an expired session, signing in again won't help,
 * so the app explains instead of silently returning people to the login page.
 * A 403 WITHOUT one of these codes (e.g. "wrong password" on Delete my account)
 * is an ordinary refusal and must not log anyone out.
 */
export const BLOCK_CODES = ["institution_suspended", "account_deactivated"] as const;
export type BlockCode = (typeof BLOCK_CODES)[number];
export const isBlockCode = (c: unknown): c is BlockCode =>
  typeof c === "string" && (BLOCK_CODES as readonly string[]).includes(c);

export type BlockedNotice = { code: BlockCode; message: string; supportEmail: string | null };
const BLOCKED_KEY = "sojip_blocked";

/** Remembered (for this tab only) so the explanation survives the redirect to /account-blocked. */
function rememberBlocked(notice: BlockedNotice) {
  try {
    window.sessionStorage.setItem(BLOCKED_KEY, JSON.stringify(notice));
  } catch {
    // Storage unavailable: the page falls back to generic wording for the code.
  }
}

export function readBlockedNotice(): BlockedNotice | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.sessionStorage.getItem(BLOCKED_KEY);
    if (!raw) return null;
    const n = JSON.parse(raw);
    if (!isBlockCode(n?.code) || typeof n?.message !== "string") return null; // never trust storage blindly
    return { code: n.code, message: n.message, supportEmail: typeof n.supportEmail === "string" ? n.supportEmail : null };
  } catch {
    return null;
  }
}

export function clearBlockedNotice() {
  try {
    window.sessionStorage.removeItem(BLOCKED_KEY);
  } catch {
    // ignore
  }
}

function redirectUnlessOn(prefixes: string[], to: string) {
  if (typeof window === "undefined") return;
  if (prefixes.some((p) => window.location.pathname.startsWith(p))) return;
  window.location.href = to;
}

/**
 * The one place a failed response becomes an ApiError — used by apiFetch and
 * downloadFile alike, so they can't drift apart (they had): 401 = we don't know
 * who you are (session over), 403 + block code = we know, and you can't come in.
 */
/**
 * `detail` as a sentence, whatever shape the server sent. FastAPI's validation
 * errors (422) are a list of objects; rendering that as text crashed whole pages
 * ("Objects are not valid as a React child").
 */
function readableDetail(raw: unknown, fallback: string): string {
  if (typeof raw === "string" && raw.trim()) return raw;
  if (Array.isArray(raw)) {
    const msgs = raw
      .map((e) => {
        if (typeof e === "string") return e;
        if (!e || typeof e !== "object") return "";
        const { msg, loc } = e as { msg?: unknown; loc?: unknown };
        const field = Array.isArray(loc) ? String(loc[loc.length - 1] ?? "") : "";
        const text = typeof msg === "string" ? msg.replace(/^Value error, /, "") : "";
        return text && field && field !== "body" ? `${field.replace(/_/g, " ")}: ${text}` : text;
      })
      .filter(Boolean);
    if (msgs.length) return msgs.join("; ");
  }
  if (raw && typeof raw === "object") {
    const { message, msg } = raw as { message?: unknown; msg?: unknown };
    if (typeof message === "string" && message) return message;
    if (typeof msg === "string" && msg) return msg;
  }
  return fallback;
}

async function throwForFailedResponse(response: Response, fallback: string): Promise<never> {
  let detail = fallback;
  let code: string | undefined;
  let supportEmail: string | null = null;
  let body: Record<string, unknown> | undefined;
  try {
    const data = await response.json();
    detail = readableDetail(data.detail, detail);
    if (data.detail && typeof data.detail === "object" && !Array.isArray(data.detail)) body = data.detail;
    code = data.code;
    supportEmail = data.support_email ?? null;
  } catch {
    // Not JSON: keep the fallback.
  }

  if (response.status === 401) {
    clearToken();
    redirectUnlessOn(["/login"], "/login");
    // Keep the server's words when it gave some ("Invalid credentials" on a wrong password).
    throw new ApiError(401, detail !== fallback ? detail : "Unauthorized");
  }
  if (response.status === 403 && isBlockCode(code)) {
    rememberBlocked({ code, message: detail, supportEmail });
    clearToken();
    redirectUnlessOn(["/login", "/account-blocked"], `/account-blocked?reason=${code}`);
  }
  throw new ApiError(response.status, detail, { code, supportEmail, body });
}

/**
 * True when `error` is the raw browser-level failure fetch() throws when it
 * can't even reach the server — backend down, wrong port, CORS rejection,
 * offline. This is NOT an HTTP error response (those parse into ApiError
 * with a real status code below); it's the request never completing at
 * all. Every caller sees this as `TypeError: Failed to fetch` verbatim if
 * left unhandled, which is why apiFetch/downloadFile below turn it into a
 * status-0 ApiError with an actionable message instead.
 */
function isNetworkFailure(error: unknown): boolean {
  return error instanceof TypeError;
}

const UNREACHABLE_DETAIL =
  "Can't reach the SOJIP server. Check that the backend is running and " +
  "reachable, then try again.";

async function fetchOrThrowApiError(url: string, init: RequestInit): Promise<Response> {
  try {
    return await fetch(url, init);
  } catch (e) {
    if (isNetworkFailure(e)) {
      throw new ApiError(0, UNREACHABLE_DETAIL);
    }
    throw e;
  }
}

type RequestOptions = Omit<RequestInit, "body"> & {
  body?: unknown;
  /** Stop waiting after this many ms and throw an ApiError(408). Browsers allow
   *  only ~6 connections per server, so a request that hangs for minutes can
   *  starve every other call and make the whole app look frozen. */
  timeoutMs?: number;
  /** Shown when `timeoutMs` elapses. */
  timeoutMessage?: string;
};

/** True when a request was cancelled by its caller (e.g. a Cancel button). */
export function isAbortError(e: unknown): boolean {
  return typeof e === "object" && e !== null && (e as { name?: string }).name === "AbortError";
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestOptions = {}
): Promise<T> {
  const token = getToken();
  const headers = new Headers(options.headers || {});

  if (!headers.has("Content-Type") && options.body) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const { timeoutMs, timeoutMessage, ...init } = options;
  let signal = init.signal ?? undefined;
  let timedOut = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  if (timeoutMs) {
    // One controller that fires on our timeout OR the caller's own signal.
    const controller = new AbortController();
    timer = setTimeout(() => {
      timedOut = true;
      controller.abort();
    }, timeoutMs);
    const caller = init.signal;
    if (caller) {
      if (caller.aborted) controller.abort();
      else caller.addEventListener("abort", () => controller.abort(), { once: true });
    }
    signal = controller.signal;
  }

  let response: Response;
  try {
    response = await fetchOrThrowApiError(`${API_URL}${path}`, {
      ...init,
      signal,
      headers,
      body: options.body ? JSON.stringify(options.body) : undefined,
    });
  } catch (e) {
    if (timedOut) {
      throw new ApiError(408, timeoutMessage ?? "This is taking longer than expected. Please try again.");
    }
    throw e;
  } finally {
    if (timer) clearTimeout(timer);
  }

  if (!response.ok) await throwForFailedResponse(response, `Request failed (${response.status})`);

  if (response.status === 204) {
    return undefined as T;
  }

  return response.json();
}

/**
 * Fetch a binary endpoint (e.g. a PDF) with the auth header attached, and
 * trigger a normal browser download — plain <a href="..."> can't carry the
 * Bearer token, so this does the fetch + Blob + temporary-anchor dance
 * instead. Reads the server's suggested filename from Content-Disposition
 * when present, falling back to `fallbackFilename`.
 */
export async function downloadFile(
  path: string,
  fallbackFilename: string
): Promise<void> {
  const token = getToken();
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const response = await fetchOrThrowApiError(`${API_URL}${path}`, { headers });

  if (!response.ok) await throwForFailedResponse(response, `Download failed (${response.status})`);

  const disposition = response.headers.get("Content-Disposition") || "";
  const match = disposition.match(/filename="([^"]+)"/);
  const filename = match ? match[1] : fallbackFilename;

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/**
 * Upload a file as multipart/form-data. Deliberately does NOT set a
 * Content-Type header — the browser sets it itself, including the
 * multipart boundary, which a hand-set header can't replicate.
 */
export async function apiUpload<T = unknown>(
  path: string,
  file: File,
  fieldName = "file"
): Promise<T> {
  const token = getToken();
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const formData = new FormData();
  formData.append(fieldName, file);

  const response = await fetchOrThrowApiError(`${API_URL}${path}`, {
    method: "POST",
    headers,
    body: formData,
  });

  if (!response.ok) await throwForFailedResponse(response, `Upload failed (${response.status})`);

  return response.json();
}

// ─── Background AI jobs ──────────────────────────────────
// Some AI-backed endpoints (see e.g. lib/workspace-api.ts's critiqueField)
// can take up to ~2 minutes to answer, so they don't block the HTTP
// request at all — they return a job id immediately, and the actual
// work happens in a background worker. Poll it here.

export type AiJobStatus<T> =
  | { status: "pending" }
  | { status: "done"; result: T }
  | { status: "error"; detail: string };

export function getAiJobStatus<T = unknown>(jobId: string) {
  return apiFetch<AiJobStatus<T>>(`/ai/jobs/${jobId}`);
}

/**
 * Poll a background AI job until it's done, errors, or times out.
 *
 * Pass `isCancelled` (e.g. `() => !mountedRef.current`) so a caller
 * that navigated away or unmounted stops polling and never applies a
 * stale result — this throws rather than resolving silently, so
 * callers should let a cancellation just end the attempt quietly.
 */
export async function pollAiJob<T>(
  jobId: string,
  options: {
    intervalMs?: number;
    timeoutMs?: number;
    isCancelled?: () => boolean;
  } = {}
): Promise<T> {
  const intervalMs = options.intervalMs ?? 2000;
  // A bit above the backend's own AI_TIMEOUT_SECONDS default (120s) so
  // a real (slow but successful) response isn't cut off by the poll
  // loop's own ceiling.
  const timeoutMs = options.timeoutMs ?? 150_000;
  const start = Date.now();

  while (true) {
    if (options.isCancelled?.()) {
      throw new Error("cancelled");
    }

    const poll = await getAiJobStatus<T>(jobId);
    if (poll.status === "done") return poll.result;
    if (poll.status === "error") throw new ApiError(0, poll.detail);

    if (Date.now() - start > timeoutMs) {
      throw new ApiError(
        0,
        "The AI mentor is taking longer than expected. Please try again in a moment."
      );
    }

    await new Promise((resolve) => setTimeout(resolve, intervalMs));
  }
}
