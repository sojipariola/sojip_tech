"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { BookOpen, Code2, Download, ExternalLink } from "lucide-react";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { Badge } from "@/components/ui/badge";
import { getResources, type Resource } from "@/lib/resources-api";
import { ApiError } from "@/lib/api-client";

const LEVEL_LABEL: Record<string, string> = {
  basics: "Basics",
  intermediate: "Intermediate",
  advanced: "Advanced",
};

export default function ResourceLibraryPage() {
  const [resources, setResources] = useState<Resource[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeCategory, setActiveCategory] = useState<string | null>(null);

  useEffect(() => {
    getResources()
      .then(setResources)
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load the resource library."))
      .finally(() => setLoading(false));
  }, []);

  const categories = useMemo(() => {
    const seen: string[] = [];
    for (const r of resources) if (!seen.includes(r.category)) seen.push(r.category);
    return seen;
  }, [resources]);

  const visible = activeCategory
    ? resources.filter((r) => r.category === activeCategory)
    : resources;

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <span className="text-sm text-slate-500">Resource Library</span>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-6 py-12">
        <div className="mb-8">
          <h1 className="text-3xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
            <BookOpen className="w-7 h-7 text-terracotta-500" />
            Resource Library
          </h1>
          <p className="mt-2 text-slate-500">
            Curriculum guides covering what you'll actually reach for while building on SOJIP
            &mdash; each sectioned into Basics, Intermediate, and Advanced.
          </p>
        </div>

        {categories.length > 0 && (
          <div className="mb-6 flex flex-wrap gap-2">
            <button
              onClick={() => setActiveCategory(null)}
              className={`text-xs font-medium px-3 py-1.5 rounded-full border transition ${
                activeCategory === null
                  ? "bg-terracotta-500 text-white border-terracotta-500"
                  : "bg-white text-slate-600 border-slate-200 hover:border-terracotta-300"
              }`}
            >
              All
            </button>
            {categories.map((cat) => (
              <button
                key={cat}
                onClick={() => setActiveCategory(cat)}
                className={`text-xs font-medium px-3 py-1.5 rounded-full border transition ${
                  activeCategory === cat
                    ? "bg-terracotta-500 text-white border-terracotta-500"
                    : "bg-white text-slate-600 border-slate-200 hover:border-terracotta-300"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>
        )}

        {loading && <p className="text-slate-500">Loading&hellip;</p>}
        {error && <p className="text-red-600">{error}</p>}

        {!loading && !error && visible.length === 0 && (
          <p className="text-slate-500">No resources here yet.</p>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          {visible.map((r) => (
            <ResourceCard key={r.id} r={r} />
          ))}
        </div>

        <div className="mt-10 pt-6 border-t border-slate-200">
          <Link
            href="/code-snippets"
            className="group inline-flex items-center gap-2 text-sm font-medium text-terracotta-600 hover:text-terracotta-700 transition"
          >
            <Code2 className="w-4 h-4" />
            Looking for real code to copy and modify? Browse the Code Library
            <span className="group-hover:translate-x-0.5 transition inline-block">&rarr;</span>
          </Link>
        </div>
      </main>
    </div>
  );
}

function ResourceCard({ r }: { r: Resource }) {
  // Internal explanation pages (e.g. /concepts/py-numpy) navigate in-app;
  // external PDFs/links open in a new tab, same as before.
  const isInternal = r.external_url?.startsWith("/");

  const content = (
    <>
      <div className="flex items-start justify-between gap-2">
        <h3 className="font-semibold text-slate-900 group-hover:text-terracotta-700 transition text-base">
          {r.title}
        </h3>
        <Badge variant="secondary" className="shrink-0">{r.category}</Badge>
      </div>

      <p className="mt-2 text-sm text-slate-600">{r.description}</p>

      <div className="mt-3 flex flex-wrap gap-1">
        {r.levels.map((level) => (
          <span
            key={level}
            className="text-[10px] uppercase tracking-wide font-medium px-2 py-0.5 rounded bg-slate-100 text-slate-600"
          >
            {LEVEL_LABEL[level] ?? level}
          </span>
        ))}
      </div>

      {r.topics.length > 0 && (
        <p className="mt-2 text-xs text-slate-400">{r.topics.join(" · ")}</p>
      )}

      {/* Hover-revealed strategic-use hint — same technique as the
          dashboard's project cards, just with real content fading in
          rather than only a color change. */}
      <p className="mt-2 text-xs text-terracotta-700 max-h-0 group-hover:max-h-16 opacity-0 group-hover:opacity-100 overflow-hidden transition-all duration-200">
        {isInternal
          ? "Open the full explanation \u2014 what it's for, when to reach for it, and how the pieces fit together."
          : "Download the guide \u2014 keep it on hand for whichever step of this you're stuck on."}
      </p>

      <div className="mt-3">
        {r.external_url ? (
          isInternal ? (
            <span className="inline-flex items-center gap-1.5 text-sm font-medium text-terracotta-600 group-hover:text-terracotta-700 transition">
              <BookOpen className="w-3.5 h-3.5" />
              Read the explanation
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 text-sm font-medium text-terracotta-600 group-hover:text-terracotta-700 transition">
              <Download className="w-3.5 h-3.5" />
              Open
              <ExternalLink className="w-3 h-3" />
            </span>
          )
        ) : (
          <p className="text-xs text-slate-400 italic">
            Not yet linked &mdash; ask a teacher for a copy.
          </p>
        )}
      </div>
    </>
  );

  const cardClass =
    "group block bg-white border border-slate-200 rounded-xl p-5 hover:border-terracotta-300 hover:shadow-sm transition";

  if (!r.external_url) {
    return <div className={cardClass}>{content}</div>;
  }

  if (isInternal) {
    return (
      <Link href={r.external_url} className={cardClass}>
        {content}
      </Link>
    );
  }

  return (
    <a
      href={r.external_url}
      target="_blank"
      rel="noopener noreferrer"
      className={cardClass}
    >
      {content}
    </a>
  );
}
