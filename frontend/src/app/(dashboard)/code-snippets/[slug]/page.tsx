"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Check, Copy, Loader2 } from "lucide-react";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { getSnippetGroup, Snippet, SnippetGroupDetail } from "@/lib/code-snippets-api";
import { ApiError } from "@/lib/api-client";

export default function SnippetGroupPage() {
  const params = useParams();
  const slug = params.slug as string;
  const [group, setGroup] = useState<SnippetGroupDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getSnippetGroup(slug)
      .then(setGroup)
      .catch((e) => setError(e instanceof ApiError ? e.detail : "Couldn't load these snippets."))
      .finally(() => setLoading(false));
  }, [slug]);

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-3xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <Link
            href="/code-snippets"
            className="inline-flex items-center gap-1.5 text-sm text-slate-500 hover:text-terracotta-600 transition"
          >
            <ArrowLeft className="w-4 h-4" />
            Code Library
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

        {group && (
          <>
            <span className="text-xs uppercase tracking-wide font-semibold text-terracotta-600">
              {group.language} &middot; {group.category}
            </span>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900 mt-1">
              {group.title}
            </h1>
            <p className="mt-2 text-slate-500">
              Want the explanation behind these?{" "}
              <Link href={`/concepts/${group.slug}`} className="text-terracotta-600 hover:text-terracotta-700 underline">
                Read the concept guide
              </Link>
              .
            </p>

            <div className="mt-8 space-y-6">
              {group.snippets.map((s, i) => (
                <SnippetBlock key={i} snippet={s} />
              ))}
              {group.project_solution && (
                <SnippetBlock snippet={group.project_solution} highlight />
              )}
            </div>
          </>
        )}
      </main>
    </div>
  );
}

function SnippetBlock({ snippet, highlight }: { snippet: Snippet; highlight?: boolean }) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(snippet.code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable (e.g. insecure context) — silently no-op,
      // the code is still fully visible and selectable by hand.
    }
  }

  return (
    <div
      className={`rounded-xl border overflow-hidden ${
        highlight ? "border-terracotta-300" : "border-slate-200"
      }`}
    >
      <div
        className={`flex items-center justify-between px-4 py-2.5 ${
          highlight ? "bg-terracotta-50" : "bg-slate-50"
        }`}
      >
        <span className="text-sm font-medium text-slate-700">{snippet.label}</span>
        <button
          onClick={copy}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 hover:text-terracotta-700 transition px-2 py-1 rounded hover:bg-white"
        >
          {copied ? (
            <>
              <Check className="w-3.5 h-3.5 text-emerald-600" />
              Copied
            </>
          ) : (
            <>
              <Copy className="w-3.5 h-3.5" />
              Copy
            </>
          )}
        </button>
      </div>
      <pre className="bg-slate-900 text-slate-100 text-xs leading-relaxed p-4 overflow-x-auto">
        <code>{snippet.code}</code>
      </pre>
    </div>
  );
}
