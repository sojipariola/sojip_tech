"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, Lightbulb } from "lucide-react";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { NativeSelect } from "@/components/ui/native-select";
import { ApiError } from "@/lib/api-client";
import {
  IdeaCatalogue,
  IdeaSummary,
  ideaMatches,
  listProjectIdeas,
} from "@/lib/project-ideas-api";

const ALL = "all";
/** Shown before someone searches or picks a category: one idea per category. */
const FEATURED = 9;

function featured(ideas: IdeaSummary[]): IdeaSummary[] {
  const seen = new Set<string>();
  const out: IdeaSummary[] = [];
  for (const idea of ideas) {
    if (out.length >= FEATURED) break;
    if (seen.has(idea.category)) continue;
    seen.add(idea.category);
    out.push(idea);
  }
  return out;
}

export default function ProjectIdeasPage() {
  const [catalogue, setCatalogue] = useState<IdeaCatalogue | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState(ALL);
  const [showAll, setShowAll] = useState(false);

  // A search started elsewhere (the dashboard) arrives as ?q=...
  useEffect(() => {
    const q = new URLSearchParams(window.location.search).get("q");
    if (q) setQuery(q);
  }, []);

  useEffect(() => {
    listProjectIdeas()
      .then(setCatalogue)
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the project ideas."))
      .finally(() => setLoading(false));
  }, []);

  const labels = useMemo(() => {
    const map: Record<string, string> = {};
    for (const c of catalogue?.categories ?? []) map[c.id] = c.label;
    return map;
  }, [catalogue]);

  const visible = useMemo(
    () =>
      (catalogue?.ideas ?? []).filter(
        (i) => (category === ALL || i.category === category) && ideaMatches(i, query)
      ),
    [catalogue, category, query]
  );

  const total = catalogue?.ideas.length ?? 0;
  const filtered = query.trim() !== "" || category !== ALL;
  const browsing = filtered || showAll;
  const shown = browsing ? visible : featured(catalogue?.ideas ?? []);

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-5xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <span className="text-sm text-slate-500">Project Ideas</span>
        </div>
      </header>

      <main className="max-w-5xl mx-auto px-6 py-12">
        <div className="mb-8">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <Lightbulb className="w-7 h-7 text-terracotta-500" />
            Project Ideas
          </h1>
          <p className="mt-2 text-slate-500 max-w-2xl">
            Real problems worth solving, each with who it helps, a first version to aim for
            and the risks to respect. Use one as a starting point — the thinking, the plan
            and the build are still yours.
          </p>
        </div>

        {loading && <p className="text-slate-500">Loading&hellip;</p>}
        {error && <p className="text-red-600">{error}</p>}

        {catalogue && (
          <>
            <div className="flex flex-col sm:flex-row gap-3 mb-4">
              <Input
                type="search"
                aria-label="Search project ideas"
                placeholder="Search by problem, title or technology"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="sm:flex-1"
              />
              <NativeSelect
                aria-label="Category"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="sm:w-72"
              >
                <option value={ALL}>All categories ({total})</option>
                {catalogue.categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.label} ({c.count})
                  </option>
                ))}
              </NativeSelect>
            </div>

            <div
              className="flex items-center justify-between mb-5 text-sm text-slate-500"
              role="status"
              aria-live="polite"
            >
              <span>
                {filtered
                  ? `${visible.length} of ${total} ideas`
                  : showAll
                    ? `All ${total} ideas in ${catalogue.categories.length} categories`
                    : "A few ideas to start with. Search, or pick a category, to see more."}
              </span>
              {browsing && (
                <Button
                  variant="link"
                  size="sm"
                  onClick={() => {
                    setQuery("");
                    setCategory(ALL);
                    setShowAll(false);
                  }}
                >
                  {filtered ? "Clear filters" : "Show fewer"}
                </Button>
              )}
            </div>

            {shown.length === 0 ? (
              <div className="bg-white border border-slate-200 rounded-xl px-6 py-12 text-center text-slate-500">
                No ideas match that. Try fewer words or another category.
              </div>
            ) : (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {shown.map((idea) => (
                  <IdeaCard key={idea.slug} idea={idea} categoryLabel={labels[idea.category]} />
                ))}
              </div>
            )}

            {!browsing && (
              <div className="mt-8 flex flex-col sm:flex-row items-center justify-center gap-3">
                <Button variant="outline" onClick={() => setShowAll(true)}>
                  Browse all {total} ideas
                </Button>
                <Link href="/dashboard/new">
                  <Button>
                    Start your own project
                    <ArrowRight className="w-4 h-4" />
                  </Button>
                </Link>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}

function IdeaCard({ idea, categoryLabel }: { idea: IdeaSummary; categoryLabel?: string }) {
  return (
    <Link
      href={`/project-ideas/${idea.slug}`}
      className="group flex flex-col min-w-0 bg-white border border-slate-200 rounded-xl p-4 hover:border-terracotta-300 hover:shadow-sm transition"
    >
      <span className="text-[11px] uppercase tracking-wide font-semibold text-terracotta-600">
        {categoryLabel ?? idea.category}
      </span>
      <div className="mt-1 flex items-start justify-between gap-2">
        <h2 className="font-semibold text-slate-900 group-hover:text-terracotta-700 transition">
          {idea.title}
        </h2>
        <ArrowRight className="w-4 h-4 text-slate-300 group-hover:text-terracotta-500 transition shrink-0 mt-1" />
      </div>
      <p className="mt-2 text-sm text-slate-600 line-clamp-3">{idea.problem}</p>
      <p className="mt-3 pt-3 border-t border-slate-100 text-xs text-slate-400 truncate" title={idea.stack}>
        {idea.stack}
      </p>
    </Link>
  );
}
