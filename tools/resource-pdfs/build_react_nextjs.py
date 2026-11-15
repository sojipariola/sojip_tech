# -*- coding: utf-8 -*-
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sojip_pdf_kit import DocBuilder, pdf_path

d = DocBuilder()

d.cover(
    "React &amp; Next.js",
    "Components, state, and routing &mdash; from a button that counts to a full-stack app",
    ["Teacher's Note &middot; Technical Curriculum", "Basics &middot; Intermediate &middot; Advanced"],
)

# ============================================================ BASICS
d.level_banner("Basics", "Components, props, and your first piece of state.")
d.h1("React: A Component Is a Function")
d.code(
    "function Greeting({ name }) {\n"
    "  return <h1>Hello, {name}!</h1>;\n"
    "}\n\n"
    "function App() {\n"
    "  return (\n"
    "    <div>\n"
    "      <Greeting name=\"Ada\" />\n"
    "      <Greeting name=\"Grace\" />\n"
    "    </div>\n"
    "  );\n"
    "}",
    "App.jsx",
)
d.p("JSX looks like HTML but is actually JavaScript &mdash; <font face='Courier'>{name}</font> "
    "drops a JavaScript expression into the markup. <font face='Courier'>{ name }</font> is a "
    "<b>prop</b>: data passed from a parent component down into a child.")

d.h1("State: useState")
d.code(
    "import { useState } from \"react\";\n\n"
    "function Counter() {\n"
    "  const [count, setCount] = useState(0);\n\n"
    "  return (\n"
    "    <button onClick={() => setCount(count + 1)}>\n"
    "      Clicked {count} times\n"
    "    </button>\n"
    "  );\n"
    "}"
)
d.p("<font face='Courier'>useState(0)</font> returns the current value and a function to update "
    "it. Calling <font face='Courier'>setCount</font> tells React to re-render the component with "
    "the new value &mdash; you never modify <font face='Courier'>count</font> directly.")

d.h1("Rendering Lists")
d.code(
    "function TaskList({ tasks }) {\n"
    "  return (\n"
    "    <ul>\n"
    "      {tasks.map(task => (\n"
    "        <li key={task.id}>{task.title}</li>\n"
    "      ))}\n"
    "    </ul>\n"
    "  );\n"
    "}"
)
d.callout("<b>Always set <font face='Courier'>key</font>:</b> React uses it to track which item "
          "is which across re-renders. Using the array index as the key works until items get "
          "reordered or deleted &mdash; then React can mix up which DOM node belongs to which item.")

d.exercise(
    "A counter with a reset",
    "Build the Counter component above, then add a second button that resets the count to 0. "
    "Extract the whole thing into its own file and import it into an <font face='Courier'>App</font> "
    "component that renders two independent counters side by side.",
)

d.page_break()

# ============================================================ INTERMEDIATE
d.level_banner("Intermediate", "Effects, forms, and fetching real data.")
d.h1("useEffect: Reacting to Change")
d.code(
    "import { useState, useEffect } from \"react\";\n\n"
    "function ProjectList() {\n"
    "  const [projects, setProjects] = useState([]);\n"
    "  const [loading, setLoading] = useState(true);\n\n"
    "  useEffect(() => {\n"
    "    fetch(\"/api/v1/projects\")\n"
    "      .then(res => res.json())\n"
    "      .then(data => {\n"
    "        setProjects(data);\n"
    "        setLoading(false);\n"
    "      });\n"
    "  }, []);  // empty array = run once, on mount\n\n"
    "  if (loading) return <p>Loading&hellip;</p>;\n"
    "  return <ul>{projects.map(p => <li key={p.id}>{p.name}</li>)}</ul>;\n"
    "}"
)
d.callout("<b>The dependency array is not optional.</b> Leave it off entirely and the effect "
          "runs after every render &mdash; on a data-fetching effect, that's an infinite loop of "
          "network requests. List every reactive value the effect reads inside the array.")

d.h1("Controlled Forms")
d.code(
    "function NewTaskForm({ onAdd }) {\n"
    "  const [title, setTitle] = useState(\"\");\n\n"
    "  function handleSubmit(e) {\n"
    "    e.preventDefault();\n"
    "    if (!title.trim()) return;\n"
    "    onAdd(title);\n"
    "    setTitle(\"\");\n"
    "  }\n\n"
    "  return (\n"
    "    <form onSubmit={handleSubmit}>\n"
    "      <input value={title} onChange={e => setTitle(e.target.value)} />\n"
    "      <button type=\"submit\">Add</button>\n"
    "    </form>\n"
    "  );\n"
    "}"
)
d.p("A <b>controlled</b> input's value always comes from React state, never from the DOM directly "
    "&mdash; this is what makes validating, clearing, or transforming input trivial.")

d.h1("Custom Hooks: Sharing Logic")
d.code(
    "function useApiData(url) {\n"
    "  const [data, setData] = useState(null);\n"
    "  const [error, setError] = useState(null);\n\n"
    "  useEffect(() => {\n"
    "    fetch(url)\n"
    "      .then(res => res.ok ? res.json() : Promise.reject(res.status))\n"
    "      .then(setData)\n"
    "      .catch(setError);\n"
    "  }, [url]);\n\n"
    "  return { data, error };\n"
    "}\n\n"
    "// usage\n"
    "const { data: projects, error } = useApiData(\"/api/v1/projects\");"
)
d.p("A custom hook is just a function that calls other hooks &mdash; the moment two components "
    "need the same stateful logic, extract it into one of these instead of copy-pasting.")

d.h1("Next.js: File-Based Routing")
d.code(
    "app/\n"
    "  page.tsx                    # /\n"
    "  projects/\n"
    "    page.tsx                  # /projects\n"
    "    [slug]/\n"
    "      page.tsx                # /projects/rover (dynamic)"
)
d.code(
    "// app/projects/[slug]/page.tsx\n"
    "export default function ProjectPage({ params }: { params: { slug: string } }) {\n"
    "  return <h1>Project: {params.slug}</h1>;\n"
    "}"
)
d.exercise(
    "Fetch, search, and route",
    "Build a <font face='Courier'>useApiData</font> hook, use it to load a list of items, render "
    "them with a controlled search input filtering client-side, and make each item a Next.js link "
    "to a <font face='Courier'>[slug]</font> dynamic route showing its detail.",
)

d.page_break()

# ============================================================ ADVANCED
d.level_banner("Advanced", "Server vs. client components, performance, and real state management.")
d.h1("Next.js App Router: Server vs. Client Components")
d.p("In the App Router, every component is a <b>Server Component</b> by default &mdash; it "
    "renders on the server and ships zero JavaScript to the browser for that piece of UI. Add "
    "<font face='Courier'>\"use client\"</font> only where you actually need interactivity "
    "(state, effects, event handlers).")
d.code(
    "// app/projects/page.tsx — Server Component: can be async, can query a DB directly\n"
    "export default async function ProjectsPage() {\n"
    "  const projects = await db.project.findMany();\n"
    "  return <ProjectList projects={projects} />;\n"
    "}"
)
d.code(
    "\"use client\";\n"
    "// components/ProjectList.tsx — Client Component: needs state for the search box\n"
    "export function ProjectList({ projects }) {\n"
    "  const [query, setQuery] = useState(\"\");\n"
    "  const filtered = projects.filter(p => p.name.includes(query));\n"
    "  return (\n"
    "    <>\n"
    "      <input value={query} onChange={e => setQuery(e.target.value)} />\n"
    "      {filtered.map(p => <div key={p.id}>{p.name}</div>)}\n"
    "    </>\n"
    "  );\n"
    "}"
)
d.callout("<b>Why this matters:</b> a page with 500 read-only rows and one search box should ship "
          "the JavaScript for the search box only &mdash; not re-implement data fetching on the "
          "client and hydrate 500 rows of interactivity nobody needs.")

d.h1("State Management: Local State vs. a Store")
d.p("Not everything belongs in a global store. A rule of thumb: if only one component tree needs "
    "it, keep it local with <font face='Courier'>useState</font>. Reach for a store (Zustand, "
    "Redux, Context) only once several unrelated components need to read or change the same data.")
d.code(
    "import { create } from \"zustand\";\n\n"
    "const useAuthStore = create((set) => ({\n"
    "  user: null,\n"
    "  login: (user) => set({ user }),\n"
    "  logout: () => set({ user: null }),\n"
    "}));\n\n"
    "// any component, anywhere in the tree\n"
    "const user = useAuthStore((state) => state.user);"
)

d.h1("Performance: Memoization")
d.code(
    "const ExpensiveChart = React.memo(function ExpensiveChart({ data }) {\n"
    "  // only re-renders when `data` actually changes, not on every parent re-render\n"
    "  return <svg>{/* ... */}</svg>;\n"
    "});\n\n"
    "const sorted = useMemo(() => [...tasks].sort(byDate), [tasks]);"
)
d.callout("<b>Don't memoize everything.</b> <font face='Courier'>useMemo</font> and "
          "<font face='Courier'>React.memo</font> have their own cost (comparing dependencies "
          "every render); reach for them once you've actually measured a re-render that's "
          "expensive, not as a default habit.")

d.h1("Debounced Search, Done Right")
d.code(
    "function useDebouncedValue(value, delay) {\n"
    "  const [debounced, setDebounced] = useState(value);\n"
    "  useEffect(() => {\n"
    "    const timer = setTimeout(() => setDebounced(value), delay);\n"
    "    // cleanup: cancel the pending timer if `value` changes before the delay is up\n"
    "    return () => clearTimeout(timer);\n"
    "  }, [value, delay]);\n"
    "  return debounced;\n"
    "}"
)
d.p("The cleanup function returned from <font face='Courier'>useEffect</font> runs before the "
    "next effect and on unmount &mdash; this is what makes the debounce correct instead of firing "
    "a stale timer.")

d.exercise(
    "A production-shaped list page",
    "Rebuild your item list as a Server Component that fetches data, with a Client Component "
    "child handling search via <font face='Courier'>useDebouncedValue</font>. Wrap the rendered "
    "list in <font face='Courier'>React.memo</font> and confirm (with the React DevTools profiler) "
    "that typing in the search box no longer re-renders the whole page shell.",
)

d.build(pdf_path("react-and-nextjs"), "React & Next.js")
print("Built PDF")
