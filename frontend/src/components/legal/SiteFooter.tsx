import Link from "next/link";

import { LEGAL } from "@/lib/legal";

/** Footer for public pages: the legal links must be reachable from anywhere a
 *  person might be asked to agree to them. */
export function SiteFooter() {
  return (
    <footer className="border-t border-slate-200 bg-white">
      <div className="max-w-6xl mx-auto px-6 py-8 flex flex-wrap items-center justify-between gap-4 text-sm text-slate-500">
        <span>&copy; {new Date().getFullYear()} {LEGAL.product}</span>
        <nav className="flex items-center gap-5" aria-label="Legal">
          <Link href="/terms" className="hover:text-slate-800">Terms</Link>
          <Link href="/privacy" className="hover:text-slate-800">Privacy</Link>
          <Link href="/contact" className="hover:text-slate-800">Contact</Link>
        </nav>
      </div>
    </footer>
  );
}
