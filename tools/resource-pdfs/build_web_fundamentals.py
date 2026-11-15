# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sojip_pdf_kit import DocBuilder, pdf_path

d = DocBuilder()

d.cover(
    "Web Fundamentals",
    "HTML, CSS, and JavaScript &mdash; from a static page to an interactive, fetch-driven UI",
    ["Teacher's Note &middot; Technical Curriculum", "Basics &middot; Intermediate &middot; Advanced"],
)

# ============================================================ BASICS
d.level_banner("Basics", "Structure a page, style it, and make one thing happen when clicked.")
d.h1("HTML: Structure")
d.p("HTML describes what's on the page &mdash; headings, paragraphs, lists, links, forms. Every "
    "element is a tag, usually opened and closed.")
d.code(
    "<!DOCTYPE html>\n"
    "<html lang=\"en\">\n"
    "<head>\n"
    "  <meta charset=\"UTF-8\">\n"
    "  <title>My First Page</title>\n"
    "</head>\n"
    "<body>\n"
    "  <h1>Welcome</h1>\n"
    "  <p>This is a paragraph.</p>\n"
    "  <ul>\n"
    "    <li>First item</li>\n"
    "    <li>Second item</li>\n"
    "  </ul>\n"
    "  <a href=\"https://example.com\">A link</a>\n"
    "</body>\n"
    "</html>",
    "index.html",
)
d.h2("Forms")
d.code(
    "<form>\n"
    "  <label for=\"email\">Email</label>\n"
    "  <input type=\"email\" id=\"email\" name=\"email\" required>\n"
    "  <button type=\"submit\">Sign up</button>\n"
    "</form>"
)

d.h1("CSS: Style")
d.p("CSS selects elements and describes how they look. A selector, then property/value pairs "
    "inside braces.")
d.code(
    "h1 {\n"
    "  color: #C1592A;\n"
    "  font-size: 2rem;\n"
    "}\n\n"
    "p {\n"
    "  line-height: 1.5;\n"
    "  color: #334155;\n"
    "}\n\n"
    ".button {\n"
    "  padding: 8px 16px;\n"
    "  background: #C1592A;\n"
    "  color: white;\n"
    "  border-radius: 6px;\n"
    "}",
    "styles.css",
)
d.h2("The Box Model")
d.p("Every element is a box: content, then padding, then border, then margin, from the inside "
    "out. Most layout bugs are a misunderstanding of which of these four is actually causing the "
    "spacing you're seeing.")

d.h1("JavaScript: Making Things Happen")
d.code(
    "const button = document.querySelector(\"#save-btn\");\n\n"
    "button.addEventListener(\"click\", () => {\n"
    "  alert(\"Saved!\");\n"
    "});"
)
d.p("<font face='Courier'>querySelector</font> finds an element using a CSS selector; "
    "<font face='Courier'>addEventListener</font> runs a function whenever that event fires.")
d.exercise(
    "Build a to-do line",
    "Make an HTML page with an input and a button. When the button is clicked, read the input's "
    "value with <font face='Courier'>document.querySelector(\"#task\").value</font> and append it "
    "as a new <font face='Courier'>&lt;li&gt;</font> to a list on the page.",
)

d.page_break()

# ============================================================ INTERMEDIATE
d.level_banner("Intermediate", "Layout systems, the DOM as a live tree, and talking to a server.")
d.h1("CSS: Flexbox and Grid")
d.code(
    ".row {\n"
    "  display: flex;\n"
    "  justify-content: space-between;\n"
    "  align-items: center;\n"
    "  gap: 12px;\n"
    "}\n\n"
    ".cards {\n"
    "  display: grid;\n"
    "  grid-template-columns: repeat(3, 1fr);\n"
    "  gap: 16px;\n"
    "}"
)
d.p("Flexbox lays elements out in one direction (a row of cards, a nav bar). Grid lays them out "
    "in two (a real card layout, a dashboard). Most real UIs use both together, nested.")

d.h2("Responsive Design")
d.code(
    "@media (max-width: 640px) {\n"
    "  .cards {\n"
    "    grid-template-columns: 1fr;\n"
    "  }\n"
    "}"
)

d.h1("JavaScript: The DOM as a Live Tree")
d.code(
    "const list = document.querySelector(\"#tasks\");\n\n"
    "function addTask(text) {\n"
    "  const li = document.createElement(\"li\");\n"
    "  li.textContent = text;\n"
    "  const del = document.createElement(\"button\");\n"
    "  del.textContent = \"×\";\n"
    "  del.addEventListener(\"click\", () => li.remove());\n"
    "  li.appendChild(del);\n"
    "  list.appendChild(li);\n"
    "}"
)
d.callout("<b>Common mistake:</b> attaching an event listener inside a loop using the loop "
          "variable directly instead of the current item &mdash; with <font face='Courier'>let</font>, "
          "each iteration gets its own binding, so this works correctly; with old-style "
          "<font face='Courier'>var</font>, every listener would see the final value.")

d.h2("Fetching Data")
d.code(
    "async function loadProjects() {\n"
    "  const response = await fetch(\"/api/v1/projects\", {\n"
    "    headers: { Authorization: `Bearer ${token}` },\n"
    "  });\n"
    "  if (!response.ok) {\n"
    "    throw new Error(`Failed: ${response.status}`);\n"
    "  }\n"
    "  const projects = await response.json();\n"
    "  projects.forEach(p => addTask(p.name));\n"
    "}"
)
d.p("<font face='Courier'>fetch</font> returns a Promise, so it must be awaited (or "
    "<font face='Courier'>.then()</font>-chained). Checking <font face='Courier'>response.ok</font> "
    "matters &mdash; a 404 or 500 doesn't throw on its own, it just resolves with an error status.")

d.h1("JavaScript: Arrays and Objects, Functionally")
d.code(
    "const projects = [\n"
    "  { name: \"Rover\", phase: \"idea\" },\n"
    "  { name: \"Garden\", phase: \"blueprint\" },\n"
    "];\n\n"
    "const names = projects.map(p => p.name);\n"
    "const inIdea = projects.filter(p => p.phase === \"idea\");\n"
    "const total = projects.reduce((sum, p) => sum + 1, 0);"
)
d.exercise(
    "A live-filtering project list",
    "Fetch a list of objects (hardcode an array if you don't have an API yet), render them as "
    "cards using CSS Grid, and add a search input that filters the rendered cards by name as the "
    "user types &mdash; using <font face='Courier'>.filter()</font>, not a server round-trip.",
)

d.page_break()

# ============================================================ ADVANCED
d.level_banner("Advanced", "State that stays correct, performance, and accessibility.")
d.h1("JavaScript: Closures and State")
d.code(
    "function createCounter() {\n"
    "  let count = 0;\n"
    "  return {\n"
    "    increment: () => ++count,\n"
    "    value: () => count,\n"
    "  };\n"
    "}\n\n"
    "const counter = createCounter();\n"
    "counter.increment();\n"
    "counter.increment();\n"
    "console.log(counter.value());  // 2 — count is private to this instance"
)
d.p("A closure is a function that remembers the variables from where it was created. This is the "
    "mechanism behind every &ldquo;private&rdquo; piece of state in JavaScript &mdash; including "
    "how React's <font face='Courier'>useState</font> works under the hood.")

d.h2("Debouncing")
d.code(
    "function debounce(fn, delay) {\n"
    "  let timer;\n"
    "  return (...args) => {\n"
    "    clearTimeout(timer);\n"
    "    timer = setTimeout(() => fn(...args), delay);\n"
    "  };\n"
    "}\n\n"
    "const debouncedSearch = debounce((query) => fetchResults(query), 300);\n"
    "input.addEventListener(\"input\", (e) => debouncedSearch(e.target.value));"
)
d.p("Without debouncing, a search-as-you-type box fires a network request on every keystroke. "
    "Debouncing waits for a pause before firing &mdash; the same technique SOJIP's Lean "
    "Canvas uses to autosave: it waits about 800 milliseconds after you stop typing, then saves "
    "once, instead of sending a request on every keystroke.")

d.h1("CSS: Custom Properties and Theming")
d.code(
    ":root {\n"
    "  --color-primary: #C1592A;\n"
    "  --color-bg: #FFFFFF;\n"
    "}\n\n"
    "@media (prefers-color-scheme: dark) {\n"
    "  :root { --color-bg: #0F172A; }\n"
    "}\n\n"
    "body { background: var(--color-bg); }\n"
    ".btn-primary { background: var(--color-primary); }"
)
d.p("CSS variables let a whole theme swap (including dark mode) by changing a handful of values "
    "at <font face='Courier'>:root</font>, instead of hunting down every hardcoded color.")

d.h1("Accessibility Is Not Optional")
d.bullets([
    "Every interactive element must be reachable by keyboard alone &mdash; test by unplugging "
    "your mouse.",
    "Images need <font face='Courier'>alt</font> text; icon-only buttons need "
    "<font face='Courier'>aria-label</font>.",
    "Color contrast between text and background should meet WCAG AA (4.5:1 for normal text).",
    "Semantic HTML (<font face='Courier'>&lt;button&gt;</font>, not a "
    "<font face='Courier'>&lt;div&gt;</font> with a click handler) gets keyboard and "
    "screen-reader support for free.",
])

d.h1("Performance: What Actually Blocks Rendering")
d.code(
    "<!-- blocks parsing until downloaded and executed -->\n"
    "<script src=\"heavy.js\"></script>\n\n"
    "<!-- downloads in parallel, runs after parsing -->\n"
    "<script src=\"heavy.js\" defer></script>"
)
d.p("A large image with no explicit <font face='Courier'>width</font>/"
    "<font face='Courier'>height</font> causes layout shift as it loads &mdash; the page jumps "
    "once the browser finally learns its real size. Set dimensions (or an "
    "<font face='Courier'>aspect-ratio</font>) up front.")

d.exercise(
    "Production polish pass",
    "Take your filtering project list from Intermediate: debounce the search input, add "
    "<font face='Courier'>:root</font> CSS variables for your color palette with a dark-mode "
    "override, verify every card is reachable and actionable with the keyboard alone, and add "
    "<font face='Courier'>alt</font> text or <font face='Courier'>aria-label</font>s where a "
    "screen reader would otherwise get nothing.",
)

d.build(pdf_path("web-fundamentals"), "Web Fundamentals")
print("Built PDF")
