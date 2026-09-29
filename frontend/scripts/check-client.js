#!/usr/bin/env node
/**
 * Checks the browser side of "the AI Mentor must never make the app feel frozen".
 *
 *   npm run check:client
 *
 * Drives the real apiFetch against a fake network: a hung request must end at its
 * ceiling with a clear message (not hang for minutes), Cancel must cancel at once and
 * be distinguishable from a timeout, normal responses must be untouched, timers must
 * be cleaned up, and the waiting UI must be honest and always offer a way out.
 * Browsers allow only ~6 connections per server, so one hung request can stall the
 * whole app; these are the guards against that.
 */
const fs = require("fs");
const path = require("path");
const Module = require("module");
const ts = require("typescript");

const SRC = path.resolve(__dirname, "..", "src");
const origResolve = Module._resolveFilename;
Module._resolveFilename = function (request, ...rest) {
  if (request.startsWith("@/")) {
    const base = path.join(SRC, request.slice(2));
    for (const ext of ["", ".ts", ".tsx", "/index.ts", "/index.tsx"]) {
      if (fs.existsSync(base + ext) && fs.statSync(base + ext).isFile()) return base + ext;
    }
  }
  return origResolve.call(this, request, ...rest);
};
for (const ext of [".ts", ".tsx"]) {
  require.extensions[ext] = (module, filename) => {
    const out = ts.transpileModule(fs.readFileSync(filename, "utf8"), {
      compilerOptions: { module: "commonjs", jsx: "react-jsx", esModuleInterop: true, target: "es2019" },
    });
    module._compile(out.outputText, filename);
  };
}

const React = require("react");
const { renderToStaticMarkup } = require("react-dom/server");
let failures = 0;
const live = new Set(); const _st = global.setTimeout, _ct = global.clearTimeout;
global.setTimeout = (fn, ms, ...a) => { const id = _st(() => { live.delete(id); fn(...a); }, ms); live.add(id); return id; };
global.clearTimeout = (id) => { live.delete(id); return _ct(id); };
const check = (n, c) => { console.log((c ? "PASS" : "FAIL") + ": " + n); if (!c) failures++; };
const { apiFetch, ApiError, isAbortError } = require("@/lib/api-client");
const { askMentor, MENTOR_TIMEOUT_MS } = require("@/lib/mentor-request");
const { MentorWaiting, waitMessage } = require("@/components/shared/MentorWaiting");
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

// A network that never answers, but honours abort like a real browser fetch.
const hang = () => (url, init) => new Promise((_, reject) => {
  const abort = () => reject(new DOMException("aborted", "AbortError"));
  if (init.signal && init.signal.aborted) return abort();          // real fetch rejects at once
  init.signal && init.signal.addEventListener("abort", abort);
});

(async () => {
  // 1. the ceiling fires, as an ApiError(408) with the caller's message
  global.fetch = hang();
  let t0 = Date.now(), err;
  try { await apiFetch("/x", { timeoutMs: 200, timeoutMessage: "custom timeout text" }); } catch (e) { err = e; }
  check("a hung request ends at the ceiling (~200ms), not never", err && Date.now() - t0 < 900 && Date.now() - t0 >= 150);
  check("…as an ApiError 408 carrying the caller's message", err instanceof ApiError && err.status === 408 && err.detail === "custom timeout text");
  check("…and is NOT mistaken for a user cancel", !isAbortError(err));

  // 2. the default message when none is given
  try { await apiFetch("/x", { timeoutMs: 50 }); } catch (e) { err = e; }
  check("a sensible default timeout message", err.status === 408 && /longer than expected/.test(err.detail));

  // 3. a caller's Cancel wins, immediately, and is distinguishable from a timeout
  const ctl = new AbortController();
  t0 = Date.now();
  setTimeout(() => ctl.abort(), 50);
  try { await apiFetch("/x", { timeoutMs: 5000, signal: ctl.signal }); } catch (e) { err = e; }
  check("Cancel ends the wait at once (not after the 5s ceiling)", Date.now() - t0 < 500);
  check("…and surfaces as an abort, not a 408", isAbortError(err) && !(err instanceof ApiError));

  // 4. a signal that is already aborted never starts waiting
  const done = new AbortController(); done.abort();
  try { await apiFetch("/x", { timeoutMs: 5000, signal: done.signal }); } catch (e) { err = e; }
  check("an already-cancelled request fails immediately", isAbortError(err));

  // 5. normal responses are untouched, and the timer is cleaned up
  global.fetch = async () => new Response(JSON.stringify({ ok: 1 }), { status: 200, headers: { "Content-Type": "application/json" } });
  const res = await apiFetch("/x", { timeoutMs: 200 });
  check("a normal response passes through unchanged", res.ok === 1);
  check("…and its ceiling timer is cleaned up (0 timers left running)", live.size === 0);

  // 6. errors from the server still come through as before
  global.fetch = async () => new Response(JSON.stringify({ detail: "nope" }), { status: 409 });
  try { await apiFetch("/x", { timeoutMs: 200 }); } catch (e) { err = e; }
  check("server errors are unaffected by the ceiling", err instanceof ApiError && err.status === 409 && err.detail === "nope");

  // 7. no timeout requested => behaves exactly as before (no signal injected)
  let seenInit;
  global.fetch = async (u, init) => { seenInit = init; return new Response("{}", { status: 200 }); };
  await apiFetch("/x");
  check("without timeoutMs no abort signal is injected", !seenInit.signal);

  // 8. the mentor helper: POST, a signal, and a ceiling ABOVE the server's own budget
  let mInit;
  global.fetch = async (u, init) => { mInit = { u, ...init }; return new Response("{}", { status: 200 }); };
  await askMentor("/projects/p1/gates/idea/validate", new AbortController().signal);
  check("askMentor POSTs to the gate endpoint", mInit.method === "POST" && mInit.u.endsWith("/projects/p1/gates/idea/validate"));
  global.fetch = hang();
  const c2 = new AbortController(); setTimeout(() => c2.abort(), 50); t0 = Date.now();
  try { await askMentor("/p", c2.signal); } catch (e) { err = e; }
  check("askMentor honours the caller's Cancel (aborts within ~50ms, not the 140s ceiling)", isAbortError(err) && Date.now() - t0 < 500);
  check(`the browser ceiling (${MENTOR_TIMEOUT_MS / 1000}s) exceeds the server's worst case (120s call + 10s queue)`, MENTOR_TIMEOUT_MS > 130_000);

  // 9. the waiting UI: honest, escalating, and always with an exit
  check("message at 0s explains the usual wait", /20–90 seconds/.test(waitMessage(0)));
  check("message at 20s explains why the first question is slow", /model loads/.test(waitMessage(20)));
  check("message at 60s offers to cancel", /cancel/i.test(waitMessage(60)));
  check("escalation is monotonic (three distinct messages)", new Set([waitMessage(1), waitMessage(20), waitMessage(60)]).size === 3);
  const html = renderToStaticMarkup(React.createElement(MentorWaiting, { label: "Reading your canvas…", onCancel() {} }));
  check("waiting UI shows the label, a timer, and a Cancel button", html.includes("Reading your canvas…") && html.includes("0:00") && />Cancel</.test(html));
  check("waiting UI is announced to screen readers (role=status, aria-live)", html.includes('role="status"') && html.includes('aria-live="polite"'));

  process.exit(failures ? 1 : 0);
})();
