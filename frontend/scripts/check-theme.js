#!/usr/bin/env node
/**
 * Fails if any shadcn/ui component uses a colour token that has no definition.
 *
 *   npm run check:theme
 *
 * Background: components in src/components/ui use classes like bg-popover,
 * bg-background and bg-primary. Those only produce CSS if the token is defined
 * in tailwind.config.ts AND its value in globals.css. For a long time neither
 * was, so dropdowns and dialogs rendered with NO background and nothing
 * complained. This compiles the real CSS and checks every token in use.
 */
const fs = require("fs");
const path = require("path");
const { execFileSync } = require("child_process");

const root = path.resolve(__dirname, "..");
const css = execFileSync(
  path.join(root, "node_modules/.bin/tailwindcss"),
  ["-i", "src/app/globals.css"],
  { cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "ignore"], maxBuffer: 64 * 1024 * 1024 }
);
const globals = fs.readFileSync(path.join(root, "src/app/globals.css"), "utf8");

const TOKENS = "popover-foreground|popover|background|foreground|accent-foreground|accent|muted-foreground|muted|card-foreground|card|primary-foreground|primary|secondary-foreground|secondary|destructive-foreground|destructive|input|ring|border";
const uiDir = path.join(root, "src/components/ui");
const used = new Map();
for (const f of fs.readdirSync(uiDir).filter((n) => n.endsWith(".tsx"))) {
  const src = fs.readFileSync(path.join(uiDir, f), "utf8");
  for (const m of src.matchAll(new RegExp(`(?:bg|text|border|ring|divide)-(${TOKENS})(?![\\w-])`, "g"))) {
    if (!used.has(m[1])) used.set(m[1], new Set());
    used.get(m[1]).add(f);
  }
}

let failures = 0;
const check = (name, ok) => { console.log((ok ? "PASS" : "FAIL") + ": " + name); if (!ok) failures++; };

for (const [token, files] of [...used].sort()) {
  const defined = new RegExp(`--${token}:`).test(globals);
  const compiled = css.includes(`hsl(var(--${token})`);
  check(`token '${token}' (used in ${[...files].join(", ")}) is defined and compiles`, defined && compiled);
}
check("dropdown panels are translucent, not transparent", css.includes("hsl(var(--popover) / 0.95)"));
check("dropdown panels blur what is behind them", css.includes(".backdrop-blur-md"));
check(`at least 10 tokens are in use (the scan actually found the components)`, used.size >= 10);
process.exit(failures ? 1 : 0);
