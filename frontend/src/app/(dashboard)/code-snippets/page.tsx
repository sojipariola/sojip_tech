"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { ArrowRight, Code2 } from "lucide-react";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { listSnippetGroups, SnippetGroupSummary } from "@/lib/code-snippets-api";
import { ApiError } from "@/lib/api-client";

export default function CodeSnippetsPage() {
  const [groups, setGroups] = useState<SnippetGroupSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    listSnippetGroups()
      .then(setGroups)
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the code library."))
      .finally(() => setLoading(false));
  }, []);

  const byCategory = useMemo(() => {
    const map: Record<string, SnippetGroupSummary[]> = {};
    for (const g of groups) {
      map[g.category] = map[g.category] || [];
      map[g.category].push(g);
    }
    return map;
  }, [groups]);

  // Data Science first — it's the newest, most-requested group.
  const categoryOrder = ["Data Science", "Frontend", "Backend & Tooling", "Testing", "Mobile", "Infrastructure"];

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <span className="text-sm text-slate-500">Code Library</span>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-6 py-12">
        <div className="mb-8">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <Code2 className="w-7 h-7 text-terracotta-500" />
            Code Library
          </h1>
          <p className="mt-2 text-slate-500">
            Real, working code — grouped by topic, ready to copy, modify, and drop into your
            own project.
          </p>
        </div>

        {loading && <p className="text-slate-500">Loading&hellip;</p>}
        {error && <p className="text-red-600">{error}</p>}

        {categoryOrder
          .filter((cat) => byCategory[cat]?.length)
          .map((cat) => (
            <div key={cat} className="mb-10">
              <h2 className="text-sm uppercase tracking-wide font-semibold text-slate-400 mb-3">
                {cat}
              </h2>
              <div className="grid gap-3 sm:grid-cols-2">
                {byCategory[cat].map((g) => (
                  <SnippetCard key={g.slug} group={g} />
                ))}
              </div>
            </div>
          ))}
      </main>
    </div>
  );
}

function SnippetCard({ group }: { group: SnippetGroupSummary }) {
  return (
    <Link
      href={`/code-snippets/${group.slug}`}
      className="group block bg-white border border-slate-200 rounded-xl p-4 hover:border-terracotta-300 hover:shadow-sm transition"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0">
          <h3 className="font-semibold text-slate-900 group-hover:text-terracotta-700 transition truncate">
            {group.title}
          </h3>
          <p className="text-xs text-slate-400 mt-0.5">{group.language}</p>
        </div>
        <ArrowRight className="w-4 h-4 text-slate-300 group-hover:text-terracotta-500 transition shrink-0 mt-0.5" />
      </div>

      {/* Hover-revealed strategic hint — hidden until the card is hovered */}
      <p className="mt-2 text-xs text-slate-500 max-h-0 group-hover:max-h-12 opacity-0 group-hover:opacity-100 overflow-hidden transition-all duration-200">
        {group.snippet_count} ready-to-use snippet{group.snippet_count === 1 ? "" : "s"} &mdash;
        click through to copy any of them straight into your own code.
      </p>
    </Link>
  );
}
