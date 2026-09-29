#!/usr/bin/env node
/**
 * Guards the UI component system.
 *
 *   npm run check:components
 *
 * There must be ONE Button, ONE Input (+ Textarea, NativeSelect, Checkbox) and ONE
 * AIMentorPanel. Duplicates crept in before (two mentor panels, two button families,
 * two input families, ~130 hand-rolled buttons) and made every UI change a hunt.
 *
 * Part 1 (static)  fails on: a resurrected duplicate component, a hand-rolled call-to-action
 *                  button or hand-styled form field, or a Button that fights its variant.
 *                  Bespoke controls — tab pills, expander rows, the code editor — are
 *                  NOT flagged: only things that re-implement Button/Input.
 * Part 2 (render)  renders the canonical components and checks their behaviour.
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
const SRC_DIR = path.resolve(__dirname, "..", "src");
// Renders previews of student-designed UI on purpose: their styling is the feature.
const EXCLUDE = ["components/ui/", "components/workspace/ComponentRenderer.tsx"];

let failures = 0;
const check = (name, ok, detail) => {
  console.log((ok ? "PASS" : "FAIL") + ": " + name + (!ok && detail ? "\n        " + detail : ""));
  if (!ok) failures++;
};
const walk = (d) => fs.readdirSync(d, { withFileTypes: true }).flatMap((e) =>
  e.isDirectory() ? walk(path.join(d, e.name)) : /\.tsx?$/.test(e.name) ? [path.join(d, e.name)] : []);
const files = walk(SRC_DIR).map((f) => ({ f, rel: path.relative(SRC_DIR, f).split(path.sep).join("/"), src: fs.readFileSync(f, "utf8") }));
const app = files.filter((x) => !EXCLUDE.some((e) => x.rel.includes(e)));

function* openingTags(src, name) {
  const re = new RegExp("<" + name + "(?=[\\s>/])", "g");
  let m;
  while ((m = re.exec(src))) {
    let i = m.index + m[0].length, depth = 0, q = null;
    for (; i < src.length; i++) {
      const c = src[i];
      if (q) { if (c === q && src[i - 1] !== "\\") q = null; }
      else if (c === '"' || c === "'" || c === "`") q = c;
      else if (c === "{") depth++;
      else if (c === "}") depth--;
      else if (c === ">" && depth === 0) break;
    }
    yield { tag: src.slice(m.index, i + 1), line: src.slice(0, m.index).split("\n").length };
  }
}
const plainClass = (tag) => { const m = tag.match(/className="([^"]*)"/); return m && !/className=\{/.test(tag) ? m[1].split(/\s+/) : null; };

// ── Part 1: static rules ──
console.log("Part 1 — no duplicates, no hand-rolled buttons or fields");
for (const gone of ["components/ui/SOJIPButton.tsx", "components/ui/SOJIPInput.tsx", "components/idea/AIMentorPanel.tsx"]) {
  check(`${gone} stays deleted`, !files.some((x) => x.rel === gone));
}
const bad = files.filter((x) => /\bSOJIP(Button|Input)\b/.test(x.src)).map((x) => x.rel);
check("nothing refers to the removed SOJIPButton / SOJIPInput", bad.length === 0, bad.join(", "));
const panels = files.filter((x) => /export (default )?function AIMentorPanel\b|const AIMentorPanel\b/.test(x.src)).map((x) => x.rel);
check("exactly one AIMentorPanel exists (shared/AIMentorPanel.tsx)", panels.length === 1 && panels[0] === "components/shared/AIMentorPanel.tsx", panels.join(", "));

const violations = [];
for (const { rel, src } of app) {
  for (const { tag, line } of openingTags(src, "button")) {
    const c = plainClass(tag); if (!c) continue;
    const T = new Set(c);
    const solid = (T.has("text-white") && ([...T].some((t) => /^bg-terracotta-[567]00$/.test(t)) || T.has("bg-slate-900") || T.has("bg-red-600")));
    const outlined = T.has("border") && T.has("border-slate-300") && T.has("rounded-lg") && [...T].some((t) => t.startsWith("px-"));
    const linkish = T.has("text-terracotta-600") && ![...T].some((t) => /^(bg-|border|px-|py-|p-)/.test(t));
    if (solid || outlined || linkish) violations.push(`${rel}:${line}  hand-rolled button (${solid ? "solid" : outlined ? "outlined" : "link"}) — use <Button variant=…>`);
  }
  for (const kind of ["input", "textarea", "select"]) {
    for (const { tag, line } of openingTags(src, kind)) {
      const c = plainClass(tag); if (!c) continue;
      if (c.includes("border-slate-300") && !/type="(file|radio|hidden|range)"/.test(tag))
        violations.push(`${rel}:${line}  hand-styled <${kind}> — use ${kind === "input" ? (/type="checkbox"/.test(tag) ? "Checkbox" : "Input") : kind === "textarea" ? "Textarea" : "NativeSelect"}`);
    }
  }
  for (const { tag, line } of openingTags(src, "Button")) {
    const c = plainClass(tag); if (!c) continue;
    if (c.some((t) => /^(hover:)?bg-(terracotta|red|slate|amber|emerald)-\d+$/.test(t) || t === "text-white"))
      violations.push(`${rel}:${line}  <Button> colours itself — add a variant instead of overriding it`);
  }
}
check("no hand-rolled call-to-action buttons, hand-styled fields, or Buttons that fight their variant", violations.length === 0, violations.slice(0, 12).join("\n        "));
console.log(`      (${app.reduce((n, x) => n + [...openingTags(x.src, "button")].length, 0)} bespoke raw <button> elements remain by design: tab pills, expander rows, overlays, toggles)`);

// ── Part 2: the canonical components behave ──
console.log("\nPart 2 — the canonical components");
const { Button } = require("@/components/ui/button");
const { Input } = require("@/components/ui/input");
const { Textarea } = require("@/components/ui/textarea");
const { NativeSelect } = require("@/components/ui/native-select");
const { Checkbox } = require("@/components/ui/checkbox");
const { AIMentorPanel } = require("@/components/shared/AIMentorPanel");
const h = (C, props, ...kids) => renderToStaticMarkup(React.createElement(C, props, ...kids));

let html = h(Button, {}, "Save");
check("Button: default is the brand primary and a real <button>", html.startsWith("<button") && html.includes("bg-primary") && html.includes("Save"));
check("Button: variants render distinct styles", h(Button, { variant: "dark" }, "x").includes("bg-slate-900") && h(Button, { variant: "outline" }, "x").includes("border-input") && h(Button, { variant: "destructive" }, "x").includes("bg-destructive"));
html = h(Button, { loading: true }, "Save");
const isDisabled = (s) => /\sdisabled=""/.test(s);      // the ATTRIBUTE — "disabled:" also appears inside class names
check("Button: loading disables it, announces busy, and shows a spinner", isDisabled(html) && html.includes('aria-busy="true"') && html.includes("animate-spin"));
check("Button: a normal button is neither disabled nor busy", !isDisabled(h(Button, {}, "x")) && !h(Button, {}, "x").includes("aria-busy"));
check("Button: disabled stays disabled", isDisabled(h(Button, { disabled: true }, "x")));
html = h(Button, { asChild: true }, React.createElement("a", { href: "/pricing" }, "Pricing"));
check("Button: asChild styles a link without nesting a <button>", html.startsWith("<a") && html.includes('href="/pricing"') && html.includes("bg-primary") && !html.includes("<button"));
check("Button: a caller's layout class wins over the base (tailwind-merge)", h(Button, { className: "w-full px-8" }, "x").includes("w-full") && !h(Button, { className: "px-8" }, "x").includes("px-4"));

html = h(Input, { label: "Email", error: "Not a valid email", name: "email" });
const id = (html.match(/<label[^>]*for="([^"]+)"/) || [])[1];
check("Input: the label is bound to the control", !!id && html.includes(`id="${id}"`));
check("Input: an error is announced (role=alert), flagged invalid, and tied to the control", html.includes('role="alert"') && html.includes('aria-invalid="true"') && html.includes(`aria-describedby="${id}-error"`));
html = h(Input, { label: "Name", hint: "As on your ID", name: "n" });
check("Input: a hint is linked with aria-describedby", /aria-describedby="n-hint"/.test(html) && html.includes('id="n-hint"') && !html.includes('aria-invalid'));
check("Input: without label/error it is just the control, and className goes on it", h(Input, { className: "w-16", placeholder: "x" }).startsWith("<input") && h(Input, { className: "w-16" }).includes("w-16"));
html = h(Input, { label: "L", className: "mt-4", name: "z" });
check("Input: with a label, className lays out the WRAPPER, not the control", html.startsWith('<div class="space-y-1.5 mt-4"') && !/<input[^>]*mt-4/.test(html));
check("Input: sm size is the compact one", h(Input, { size: "sm" }).includes("py-1.5") && h(Input, {}).includes("py-2.5"));
check("Input: 16px text on small screens (stops iOS zoom-on-focus)", h(Input, {}).includes("text-base"));
check("Textarea: labelled field with the same wiring", (() => { const t = h(Textarea, { label: "Notes", error: "Required", name: "notes" }); return t.includes("<textarea") && t.includes('aria-invalid="true"') && t.includes('for="notes"'); })());
html = h(NativeSelect, { label: "Tier", name: "tier" }, React.createElement("option", { value: "a" }, "A"));
check("NativeSelect: a real <select> with its options, a decorative chevron, and a bound label", html.includes("<select") && html.includes("<option") && html.includes('aria-hidden="true"') && html.includes('for="tier"'));
check("Checkbox: native checkbox in the brand colour", h(Checkbox, {}).includes('type="checkbox"') && h(Checkbox, {}).includes("accent-primary"));

const PHASES = { idea: "canvas", plan: "task graph", blueprint: "system diagram", scaffold: "scaffold", development: "commits", deployment: "deployment plan", maintenance: "retrospective" };
for (const [phase, word] of Object.entries(PHASES)) {
  html = h(AIMentorPanel, { projectId: "p1", gate: phase });
  check(`AIMentorPanel (${phase}): one panel, phase-specific copy, and a proper button`, html.includes("AI Mentor") && html.includes(word) && html.includes("Ask the AI Mentor") && /<button[^>]*type="button"/.test(html));
}
check("AIMentorPanel: a caller's description overrides the default", h(AIMentorPanel, { projectId: "p", gate: "idea", description: "Custom words here" }).includes("Custom words here"));

process.exit(failures ? 1 : 0);
