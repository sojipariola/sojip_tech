"use client";

import { ReactNode, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Loader2, ShieldAlert } from "lucide-react";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { ApiError } from "@/lib/api-client";
import { getProjectIdea, IdeaDetail, splitStages } from "@/lib/project-ideas-api";

const LEVELS = [
  { key: "beginner", label: "Beginner" },
  { key: "intermediate", label: "Intermediate" },
  { key: "professional", label: "Professional" },
] as const;

export default function ProjectIdeaPage() {
  const params = useParams();
  const slug = params.slug as string;
  const [idea, setIdea] = useState<IdeaDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setLoading(true);
    setError(null);
    setIdea(null);
    getProjectIdea(slug)
      .then(setIdea)
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load this idea."))
      .finally(() => setLoading(false));
  }, [slug]);

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-3xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <Link
            href="/project-ideas"
            className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-terracotta-600 transition"
          >
            <ArrowLeft className="w-4 h-4" />
            Project Ideas
          </Link>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-6 py-12">
        {loading && (
          <div className="flex items-center gap-2 text-slate-400" role="status">
            <Loader2 className="w-4 h-4 animate-spin" />
            Loading&hellip;
          </div>
        )}
        {error && <p className="text-red-600">{error}</p>}

        {idea && (
          <>
            <span className="text-xs uppercase tracking-wide font-semibold text-terracotta-600">
              {idea.category_label} &middot; Idea {idea.num}
            </span>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900 mt-1">{idea.title}</h1>
            <p className="mt-3 text-lg text-slate-700">{idea.problem}</p>

            <div className="mt-8 space-y-4">
              <Section title="Who it's for">{idea.users}</Section>

              <Section title="A first version to aim for" hint="The smallest thing that helps a real person.">
                {idea.mvp}
              </Section>

              <Section title="One way to build it" hint="A suggestion, not a requirement — use what you know.">
                <p>{idea.stack}</p>
                <p className="mt-3 text-slate-500">
                  <span className="font-medium text-slate-600">Folder layout:</span> {idea.scaffold}
                </p>
              </Section>

              <Section title="How to test it">
                <ol className="list-decimal pl-5 space-y-1">
                  {splitStages(idea.tests).map((stage, i) => (
                    <li key={i}>{stage}</li>
                  ))}
                </ol>
              </Section>

              <Section title="Getting it live">{idea.deploy}</Section>

              <Section title="Where it could go next">{idea.improvements}</Section>

              <section className="rounded-xl border border-amber-200 bg-amber-50 p-5">
                <h2 className="flex items-center gap-2 text-sm font-semibold text-amber-900">
                  <ShieldAlert className="w-4 h-4" />
                  Risks and rules to respect
                </h2>
                <p className="mt-2 text-sm text-amber-900">{idea.risk}</p>
                <p className="mt-2 text-sm text-amber-800">
                  <span className="font-medium">Rules that may apply:</span> {idea.curriculum.regs}
                </p>
              </section>

              <section className="bg-white border border-slate-200 rounded-xl p-5">
                <h2 className="text-sm font-semibold text-slate-900">How far to take it</h2>
                <p className="mt-0.5 text-xs text-slate-400">{idea.curriculum.domain}</p>
                <div className="mt-4 grid gap-4 sm:grid-cols-3">
                  {LEVELS.map(({ key, label }) => (
                    <div key={key}>
                      <h3 className="text-xs uppercase tracking-wide font-semibold text-terracotta-600">
                        {label}
                      </h3>
                      <p className="mt-1 text-sm text-slate-600">{idea.curriculum[key]}</p>
                    </div>
                  ))}
                </div>
              </section>
            </div>

            {idea.related.length > 0 && (
              <div className="mt-10 pt-6 border-t border-slate-200">
                <h2 className="text-sm uppercase tracking-wide font-semibold text-slate-400 mb-3">
                  More in {idea.category_label}
                </h2>
                <ul className="grid gap-2 sm:grid-cols-2">
                  {idea.related.map((r) => (
                    <li key={r.slug}>
                      <Link
                        href={`/project-ideas/${r.slug}`}
                        className="block bg-white border border-slate-200 rounded-lg px-3 py-2 text-sm text-slate-700 hover:border-terracotta-300 hover:text-terracotta-700 transition"
                      >
                        {r.title}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </>
        )}
      </main>
    </div>
  );
}

function Section({ title, hint, children }: { title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="bg-white border border-slate-200 rounded-xl p-5">
      <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
      {hint && <p className="mt-0.5 text-xs text-slate-400">{hint}</p>}
      <div className="mt-2 text-sm text-slate-600">{children}</div>
    </section>
  );
}
