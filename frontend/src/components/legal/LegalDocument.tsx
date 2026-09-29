import Link from "next/link";
import type { ReactNode } from "react";

import { Logo } from "@/components/shared/Logo";
import { SiteFooter } from "@/components/legal/SiteFooter";
import { LEGAL, isDraft, unresolvedPlaceholders } from "@/lib/legal";

/** Shared layout for the Terms, Privacy Policy and Contact pages. */
export function LegalDocument({
  title,
  intro,
  children,
}: {
  title: string;
  intro?: string;
  children: ReactNode;
}) {
  return (
    <div className="min-h-screen bg-offwhite flex flex-col">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-3xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link href="/" aria-label="SOJIP home">
            <Logo markClassName="w-6 h-6" textClassName="text-lg" />
          </Link>
          <Link href="/login" className="text-sm text-slate-600 hover:text-slate-900">
            Sign in
          </Link>
        </div>
      </header>

      <main className="flex-1 max-w-3xl w-full mx-auto px-6 py-12">
        {isDraft() && (
          <div
            role="note"
            className="mb-8 rounded-lg border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900"
          >
            <strong>Draft &mdash; not yet reviewed by a lawyer.</strong> Text in [square
            brackets] is a placeholder still to be completed
            {unresolvedPlaceholders().length > 0 && (
              <> ({unresolvedPlaceholders().length} remaining)</>
            )}
            . This notice disappears once the details are filled in and the document has been
            reviewed.
          </div>
        )}
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">{title}</h1>
        <p className="mt-2 text-sm text-slate-500">
          Version {LEGAL.effectiveDate} &middot; in effect from {LEGAL.effectiveDate}
        </p>
        {intro && <p className="mt-6 text-lg text-slate-700 leading-relaxed">{intro}</p>}
        <div className="mt-8 space-y-8">{children}</div>
      </main>

      <SiteFooter />
    </div>
  );
}

export function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section>
      <h2 className="text-xl font-semibold text-slate-900 mb-3">{title}</h2>
      <div className="space-y-3 text-slate-700 leading-relaxed">{children}</div>
    </section>
  );
}

export function List({ children }: { children: ReactNode }) {
  return <ul className="list-disc pl-6 space-y-1.5">{children}</ul>;
}
