#!/usr/bin/env node
/**
 * Quick automated accessibility scan of the PUBLIC pages (axe-core in jsdom).
 *
 *   npm i --no-save axe-core jsdom        # not a project dependency, on purpose
 *   node scripts/a11y-scan.js http://localhost:3001
 *
 * Limits: jsdom has no layout, so this CANNOT judge colour contrast, keyboard order or
 * focus, and it only sees server-rendered HTML (no signed-in screens, no dialogs).
 * It catches structural problems (landmarks, labels, names, headings, alt text).
 * Follow it with axe DevTools / Lighthouse in a real browser.
 */
const { JSDOM } = require("jsdom"); const axe = require("axe-core");
const BASE = (process.argv[2] || "http://localhost:3001").replace(/\/$/, "");
const pages = ["/", "/login", "/register", "/forgot-password", "/pricing", "/terms", "/privacy", "/contact", "/account-blocked"];
(async () => {
  let total = 0;
  for (const p of pages) {
    const html = await (await fetch(BASE + p)).text();
    const dom = new JSDOM(html, { runScripts: "outside-only", url: BASE + p });
    dom.window.eval(axe.source);
    const r = await dom.window.axe.run(dom.window.document, { rules: { "color-contrast": { enabled: false } }, resultTypes: ["violations"] });
    console.log(`${p.padEnd(18)} ${r.violations.length} violation(s)`);
    for (const v of r.violations) {
      total++;
      console.log(`   [${v.impact}] ${v.id}: ${v.help}  (${v.nodes.length} element(s))`);
      for (const n of v.nodes.slice(0, 2)) console.log(`        ${n.html.replace(/\s+/g, " ").slice(0, 130)}`);
    }
  }
  console.log(`\nTOTAL violations across ${pages.length} pages: ${total}`);
})();
