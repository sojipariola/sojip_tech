"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, ExternalLink, Loader2 } from "lucide-react";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { ConceptDetail, getConcept } from "@/lib/concepts-api";
import { ApiError } from "@/lib/api-client";

export default function ConceptPage() {
  const params = useParams();
  const slug = params.slug as string;
  const [concept, setConcept] = useState<ConceptDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getConcept(slug)
      .then(setConcept)
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load this concept."))
      .finally(() => setLoading(false));
  }, [slug]);

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-3xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <Link
            href="/resources"
            className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-terracotta-600 transition"
          >
            <ArrowLeft className="w-4 h-4" />
            Resource Library
          </Link>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-6 py-12">
        {loading && (
          <div className="flex items-center gap-2 text-slate-400">
            <Loader2 className="w-4 h-4 animate-spin" />
            Loading&hellip;
          </div>
        )}
        {error && <p className="text-red-600">{error}</p>}

        {concept && (
          <>
            <span className="text-xs uppercase tracking-wide font-semibold text-terracotta-600">
              {concept.language} &middot; {concept.category}
            </span>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900 mt-1">
              {concept.title}
            </h1>
            <p className="mt-2 text-lg text-slate-500 italic">{concept.tagline}</p>

            <Section title="Overview">
              <p className="text-slate-700 leading-relaxed">{concept.overview}</p>
            </Section>

            {concept.prerequisites.length > 0 && (
              <Section title="Before you start">
                <BulletList items={concept.prerequisites} />
              </Section>
            )}

            <Section title="Learning objectives">
              <BulletList items={concept.objectives} />
            </Section>

            <Section title="Core concepts">
              <BulletList items={concept.concepts} />
            </Section>

            {concept.sessions.length > 0 && (
              <Section title="Session by session">
                <div className="space-y-5">
                  {concept.sessions.map((s, i) => (
                    <div key={i}>
                      <h3 className="font-semibold text-slate-900 mb-1">
                        Session {i + 1}: {s.title}
                      </h3>
                      <p className="text-sm text-slate-600 leading-relaxed">{s.note}</p>
                    </div>
                  ))}
                </div>
              </Section>
            )}

            {concept.resources.length > 0 && (
              <Section title="Further reading">
                <ul className="space-y-1.5">
                  {concept.resources.map((r, i) => (
                    <li key={i}>
                      <a
                        href={r.url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 text-sm text-terracotta-600 hover:text-terracotta-700 transition"
                      >
                        {r.label}
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    </li>
                  ))}
                </ul>
              </Section>
            )}

            <div className="mt-10 pt-6 border-t border-slate-200">
              <Link
                href={`/code-snippets/${concept.slug}`}
                className="inline-flex items-center gap-1.5 text-sm font-medium text-white bg-terracotta-600 hover:bg-terracotta-700 transition px-4 py-2 rounded-lg"
              >
                See copyable code for {concept.title} &rarr;
              </Link>
            </div>
          </>
        )}
      </main>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="mt-8">
      <h2 className="text-sm uppercase tracking-wide font-semibold text-slate-400 mb-2">
        {title}
      </h2>
      {children}
    </section>
  );
}

function BulletList({ items }: { items: string[] }) {
  return (
    <ul className="space-y-1.5">
      {items.map((item, i) => (
        <li key={i} className="flex gap-2 text-sm text-slate-700">
          <span className="text-terracotta-500 shrink-0">&bull;</span>
          {item}
        </li>
      ))}
    </ul>
  );
}
