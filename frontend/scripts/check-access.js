#!/usr/bin/env node
/**
 * Checks what people see when they can't come in.
 *
 *   npm run check:access
 *
 * A student at a suspended institution used to be told "Invalid credentials" (even with the
 * right password) and, mid-session, silently bounced to the login page. These checks drive the
 * real apiFetch with fake server responses and render the real notice.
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
const check = (name, ok) => { console.log((ok ? "PASS" : "FAIL") + ": " + name); if (!ok) failures++; };

// A browser-ish world for the client library.
const store = () => { const m = new Map(); return { getItem: (k) => (m.has(k) ? m.get(k) : null), setItem: (k, v) => m.set(k, String(v)), removeItem: (k) => m.delete(k), _m: m }; };
function world(pathname) {
  global.localStorage = store();
  global.window = { location: { pathname, href: "" }, sessionStorage: store(), localStorage: global.localStorage };
  global.localStorage.setItem("sojip_token", "a-session-token");
}
const reply = (status, body) => async () => new Response(typeof body === "string" ? body : JSON.stringify(body), { status });
const {
  apiFetch, downloadFile, apiUpload, ApiError, BLOCK_CODES, isBlockCode, readBlockedNotice,
} = require("@/lib/api-client");
const { AccessBlockedNotice } = require("@/components/auth/AccessBlockedNotice");

const SUSPENDED = { detail: "Your institution's access to SOJIP is currently suspended. Your work hasn't been deleted. Please contact your institution's administrator — they can ask SOJIP to restore access.", code: "institution_suspended", support_email: "help@sojip.com" };
const attempt = async (call) => { try { await call(); return null; } catch (e) { return e; } };

(async () => {
  // ── mid-session: someone signed in finds their institution suspended ──
  world("/dashboard"); global.fetch = reply(403, SUSPENDED);
  let err = await attempt(() => apiFetch("/projects"));
  check("mid-session block: raised as an ApiError carrying the reason and the support address", err instanceof ApiError && err.status === 403 && err.code === "institution_suspended" && err.supportEmail === "help@sojip.com");
  check("mid-session block: they are sent to the explanation page, not silently to /login", window.location.href === "/account-blocked?reason=institution_suspended");
  check("mid-session block: the dead session is cleared", localStorage.getItem("sojip_token") === null);
  const kept = readBlockedNotice();
  check("mid-session block: the server's own wording is kept for that page", kept && kept.code === "institution_suspended" && /hasn't been deleted/.test(kept.message) && kept.supportEmail === "help@sojip.com");

  // ── at sign-in: the login page shows the notice itself; no redirect ──
  world("/login"); global.fetch = reply(403, SUSPENDED);
  err = await attempt(() => apiFetch("/auth/login", { method: "POST", body: { tenant_slug: "a", email: "b", password: "c" } }));
  check("at sign-in: the error still reaches the login page with its code", err instanceof ApiError && err.code === "institution_suspended");
  check("at sign-in: no redirect (the login page explains it in place)", window.location.href === "");
  world("/account-blocked"); global.fetch = reply(403, SUSPENDED);
  await attempt(() => apiFetch("/auth/me"));
  check("on the explanation page: no redirect (no loop)", window.location.href === "");

  // ── deactivated account ──
  world("/dashboard"); global.fetch = reply(403, { detail: "Your account has been deactivated…", code: "account_deactivated", support_email: null });
  err = await attempt(() => apiFetch("/projects"));
  check("a deactivated account is handled the same way", err.code === "account_deactivated" && window.location.href === "/account-blocked?reason=account_deactivated");

  // ── ordinary refusals must NOT log anyone out ──
  world("/profile"); global.fetch = reply(403, { detail: "That password isn't right." });
  err = await attempt(() => apiFetch("/users/me", { method: "DELETE", body: { password: "x" } }));
  check("a plain 403 (e.g. wrong password on Delete my account) is just an error…", err instanceof ApiError && err.status === 403 && err.code === undefined);
  check("…it does not redirect, clear the session, or store a notice", window.location.href === "" && localStorage.getItem("sojip_token") === "a-session-token" && readBlockedNotice() === null);
  world("/profile"); global.fetch = reply(403, { detail: "x", code: "something_new_the_app_doesnt_know" });
  err = await attempt(() => apiFetch("/x"));
  check("an unrecognised code is treated as an ordinary error, not a block", window.location.href === "" && localStorage.getItem("sojip_token") === "a-session-token" && !isBlockCode(err.code));
  check("the block codes the app recognises are exactly the two the server sends", JSON.stringify([...BLOCK_CODES]) === JSON.stringify(["institution_suspended", "account_deactivated"]));

  // ── 401 behaviour, now with the server's own words ──
  world("/login"); global.fetch = reply(401, { detail: "Invalid credentials" });
  err = await attempt(() => apiFetch("/auth/login", { method: "POST", body: {} }));
  check("a wrong password shows the server's 'Invalid credentials', not a bare 'Unauthorized'", err.status === 401 && err.detail === "Invalid credentials" && window.location.href === "");
  world("/dashboard"); global.fetch = reply(401, { detail: "Invalid or expired token" });
  err = await attempt(() => apiFetch("/projects"));
  check("an expired session still goes back to /login and clears the token", window.location.href === "/login" && localStorage.getItem("sojip_token") === null);
  world("/dashboard"); global.fetch = reply(401, "<html>");
  err = await attempt(() => apiFetch("/projects"));
  check("a 401 with no JSON body falls back to 'Unauthorized'", err.detail === "Unauthorized");
  world("/dashboard"); global.fetch = reply(502, "<html>Bad gateway</html>");
  err = await attempt(() => apiFetch("/projects"));
  check("a non-JSON error page (502) becomes a plain ApiError, not a crash", err instanceof ApiError && err.status === 502 && /Request failed/.test(err.detail) && window.location.href === "");

  // ── downloads and uploads take the same path ──
  world("/profile"); global.fetch = reply(403, SUSPENDED);
  err = await attempt(() => downloadFile("/users/me/export", "x.json"));
  check("a download by a blocked person is explained too", err && err.code === "institution_suspended" && window.location.href.startsWith("/account-blocked"));
  world("/profile"); global.fetch = reply(403, SUSPENDED);
  err = await attempt(() => apiUpload("/users/me/avatar", new Blob(["x"])));
  check("…and so is an upload", err && err.code === "institution_suspended" && window.location.href.startsWith("/account-blocked"));

  // ── what's remembered is never trusted blindly ──
  world("/x");
  window.sessionStorage.setItem("sojip_blocked", JSON.stringify({ code: "javascript:alert(1)", message: "hi", supportEmail: null }));
  check("a tampered stored notice is ignored", readBlockedNotice() === null);
  window.sessionStorage.setItem("sojip_blocked", "{not json");
  check("a corrupt stored notice is ignored", readBlockedNotice() === null);

  // ── the notice itself ──
  const html = (props) => renderToStaticMarkup(React.createElement(AccessBlockedNotice, props));
  let h = html({ code: "institution_suspended", message: SUSPENDED.detail, supportEmail: "help@sojip.com" });
  const text = (s) => s.replace(/&#x27;/g, "'");   // React escapes apostrophes in HTML output
  check("notice: says the institution's access is paused, in the server's own words", /access to SOJIP is paused/.test(text(h)) && text(h).includes(SUSPENDED.detail));
  check("notice: reassures that work isn't deleted and points a student at their administrator", text(h).includes("hasn't been deleted") && text(h).includes("institution's administrator"));
  check("notice: gives the support address as a mailto link", h.includes('href="mailto:help@sojip.com"') && !h.includes('href="/contact"'));
  check("notice: is announced to screen readers and tagged with its code", h.includes('role="alert"') && h.includes('data-block-code="institution_suspended"'));
  h = html({ code: "institution_suspended" });
  check("notice: with no support address it links to the Contact page", h.includes('href="/contact"') && !h.includes("mailto:"));
  check("notice: with no message it still explains (fixed fallback wording)", /currently suspended/.test(h) && /administrator/.test(h));
  h = html({ code: "institution_suspended", supportEmail: "javascript:alert(1)" });
  check("notice: a malformed support address can never become a javascript: link", !h.includes("javascript:") && h.includes('href="/contact"'));
  h = html({ code: "institution_suspended", message: "<img src=x onerror=alert(1)>" });
  check("notice: a message is shown as text, never as HTML", h.includes("&lt;img") && !h.includes("<img"));
  h = html({ code: "account_deactivated", message: "Your account has been deactivated…" });
  check("notice: a deactivated account has its own headline and icon", /account has been deactivated/i.test(h) && !/institution's access/.test(h));
  check("notice: never uses the words 'Invalid credentials' (it isn't a wrong password)", !/invalid credentials/i.test(html({ code: "institution_suspended" })));

  // ── wiring: the pages actually use all of this ──
  const src = (p) => fs.readFileSync(path.resolve(__dirname, "..", "src", p), "utf8");
  const login = src("app/(auth)/login/page.tsx"), page = src("app/(auth)/account-blocked/page.tsx");
  check("wiring: the login page shows the notice for a block code", /isBlockCode\(err\.code\)/.test(login) && /<AccessBlockedNotice/.test(login));
  check("wiring: the explanation page shows the notice", /<AccessBlockedNotice/.test(page));
  check("wiring: the explanation page never takes wording from the URL (it could be forged)", !/get\(["'](message|msg|text|detail)["']\)/.test(page));

  process.exit(failures ? 1 : 0);
})();
