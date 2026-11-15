import Link from "next/link";
import { ArrowLeft } from "lucide-react";

import { Logo } from "@/components/shared/Logo";
import { NotificationBell } from "@/components/shared/NotificationBell";

/**
 * The left side of every in-app page header: the SOJIP logo, then the
 * page's "back" link.
 *
 * Every page used to hand-roll its own bare "← Dashboard" link, which
 * meant the logo vanished the moment you opened a project. Keeping the
 * cluster in one place means the branding stays consistent everywhere
 * and can be changed in one file.
 *
 * The wordmark hides below the `sm` breakpoint (the mark alone stays),
 * so the header doesn't crowd a phone screen next to the project name.
 */
export function HeaderBrand({
  logoHref = "/dashboard",
  backHref = "/dashboard",
  backLabel = "Dashboard",
  showBack = true,
}: {
  /** Where clicking the logo goes. */
  logoHref?: string;
  backHref?: string;
  backLabel?: string;
  /** Public pages (e.g. Pricing) show the logo only, no back link. */
  showBack?: boolean;
}) {
  return (
    <div className="flex items-center gap-4 min-w-0">
      <Link href={logoHref} aria-label="SOJIP home" className="shrink-0">
        <Logo
          markClassName="w-6 h-6"
          textClassName="hidden sm:inline text-lg"
        />
      </Link>

      {showBack && (
        <>
          <span className="h-5 w-px bg-slate-200 shrink-0" aria-hidden="true" />
          <Link
            href={backHref}
            className="inline-flex items-center gap-2 text-sm text-slate-500 hover:text-slate-700 transition"
          >
            <ArrowLeft className="w-4 h-4" />
            {backLabel}
          </Link>
          {/* Placed here rather than a true top-right corner: HeaderBrand
              is the one piece every dashboard page already shares, so
              this is the only spot that makes the bell show up
              everywhere without editing every page's own header. */}
          <NotificationBell />
        </>
      )}
    </div>
  );
}
