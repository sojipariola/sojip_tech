#!/usr/bin/env node
/**
 * Checks the Terms, Privacy Policy and Contact pages.
 *
 *   npm run check:legal            (CI) the pages behave correctly whatever state
 *                                  src/lib/legal.ts is in
 *   npm run check:legal -- --strict  (BEFORE LAUNCH) fails, listing what's left,
 *                                  while any placeholder remains or a lawyer has
 *                                  not signed the documents off
 *
 * It renders the real pages (TypeScript is compiled on the fly) and inspects the
 * HTML. Key property: once every configured value is filled in, NO bracketed
 * placeholder may remain anywhere in the rendered text, so an unfinished clause
 * can't hide in page copy outside the config.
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
const { LEGAL, isDraft, unresolvedPlaceholders } = require("@/lib/legal");
const pages = {
  Terms: require("@/app/terms/page").default,
  Privacy: require("@/app/privacy/page").default,
  Contact: require("@/app/contact/page").default,
};
const html = (C) => renderToStaticMarkup(React.createElement(C));

// ── strict mode: is it actually ready to publish? ──
if (process.argv.includes("--strict")) {
  const left = unresolvedPlaceholders();
  const problems = [];
  if (left.length) problems.push(`${left.length} placeholder(s) still to fill in src/lib/legal.ts: ${left.join(", ")}`);
  if (!LEGAL.reviewedByCounsel) problems.push("reviewedByCounsel is false — have a lawyer review both documents, then set it to true");
  if (problems.length) {
    console.error("NOT READY TO LAUNCH — the legal pages are still a draft:\n  - " + problems.join("\n  - "));
    process.exit(1);
  }
  console.log("legal pages are complete and marked as reviewed");
  process.exit(0);
}

// ── normal mode: behaviour holds whatever state the config is in ──
const original = { ...LEGAL };
let failures = 0;
const check = (name, ok) => {
  console.log((ok ? "PASS" : "FAIL") + ": " + name);
  if (!ok) failures++;
};
const fillAll = () => {
  for (const [k, v] of Object.entries(LEGAL)) {
    if (typeof v === "string" && v.startsWith("[")) LEGAL[k] = "Filled in for the check: " + k;
  }
};

// 1. One placeholder left => every page warns, and says how many remain.
fillAll();
LEGAL.entityName = "[COMPANY LEGAL NAME]";
LEGAL.reviewedByCounsel = true;
for (const [name, C] of Object.entries(pages)) {
  const h = html(C);
  check(`${name}: an unresolved placeholder triggers the draft banner`, isDraft() && h.includes("not yet reviewed by a lawyer"));
  check(`${name}: the banner counts what is left`, h.includes("(1 remaining)"));
}

// 2. Everything filled in but not reviewed => still a draft.
fillAll();
LEGAL.reviewedByCounsel = false;
check("filled in but not lawyer-reviewed is still a draft", isDraft() && html(pages.Terms).includes("not yet reviewed"));

// 3. Filled in AND reviewed => banner gone, and no placeholder text anywhere.
LEGAL.reviewedByCounsel = true;
check("filled in and reviewed is not a draft", !isDraft());
for (const [name, C] of Object.entries(pages)) {
  const h = html(C);
  const leftovers = h.match(/\[[A-Z][A-Za-z ,:'\-/]{5,}\]/g) || [];
  check(`${name}: banner gone`, !h.includes("not yet reviewed by a lawyer"));
  check(`${name}: no [PLACEHOLDER] text left in the page (${leftovers.length})`, leftovers.length === 0);
  check(`${name}: footer links to Terms, Privacy and Contact`, ['href="/terms"', 'href="/privacy"', 'href="/contact"'].every((x) => h.includes(x)));
}

// 4. Content the documents must carry.
const privacy = html(pages.Privacy);
check("Privacy points to the profile page for download and deletion", privacy.includes('href="/profile"') && privacy.includes("Download my data") && privacy.includes("Delete my account"));
check("Privacy states the age rule from the config", privacy.includes(`at least ${LEGAL.minAge}`));
check("Privacy states the backup window from the config", privacy.includes(`${LEGAL.backupRetentionDays} days`));
check("Privacy says there are no cookies", privacy.includes("sets no cookies"));
check("Terms link to the Privacy Policy", html(pages.Terms).includes('href="/privacy"'));

Object.assign(LEGAL, original);
process.exit(failures ? 1 : 0);
