import Link from "next/link";
import { LifeBuoy, PauseCircle, UserX } from "lucide-react";

import type { BlockCode } from "@/lib/api-client";

const COPY: Record<BlockCode, { title: string; fallback: string }> = {
  institution_suspended: {
    title: "Your institution's access to SOJIP is paused",
    fallback:
      "Your institution's access to SOJIP is currently suspended. Your work hasn't been deleted. " +
      "Please contact your institution's administrator — they can ask SOJIP to restore access.",
  },
  account_deactivated: {
    title: "Your account has been deactivated",
    fallback:
      "Your account has been deactivated by your institution's administrator. Your work hasn't " +
      "been deleted. Please contact your administrator to have it restored.",
  },
};

// Only ever put an address in a mailto: link if it looks like one — a bad value in the
// server's config must not become a `javascript:` link.
const LOOKS_LIKE_EMAIL = /^[^\s@<>"'()]+@[^\s@<>"'()]+\.[^\s@<>"'()]+$/;

/**
 * Tells someone WHY they can't come in, in plain words, and where to get help.
 *
 * Shown instead of "Invalid credentials" when the password was right but the
 * institution is suspended or the account deactivated — and on /account-blocked
 * when that happens mid-session. Deliberately calm (amber, not red): it isn't
 * the person's mistake, and nothing has been lost.
 *
 * The `message` comes from the server already tailored to who they are (a student is
 * pointed at their administrator, an administrator at SOJIP support).
 */
export function AccessBlockedNotice({
  code,
  message,
  supportEmail,
  className = "",
}: {
  code: BlockCode;
  message?: string | null;
  supportEmail?: string | null;
  className?: string;
}) {
  const copy = COPY[code];
  const Icon = code === "institution_suspended" ? PauseCircle : UserX;
  const email = supportEmail && LOOKS_LIKE_EMAIL.test(supportEmail) ? supportEmail : null;

  return (
    <div
      role="alert"
      data-block-code={code}
      className={`rounded-xl border border-amber-200 bg-amber-50 p-4 text-amber-950 ${className}`}
    >
      <div className="flex items-start gap-3">
        <Icon aria-hidden="true" className="mt-0.5 h-5 w-5 shrink-0 text-amber-700" />
        <div className="space-y-2">
          <p className="font-semibold leading-snug">{copy.title}</p>
          <p className="text-sm leading-relaxed">{message || copy.fallback}</p>
          <p className="flex items-center gap-1.5 pt-1 text-sm">
            <LifeBuoy aria-hidden="true" className="h-4 w-4 shrink-0 text-amber-700" />
            <span>
              Need help?{" "}
              {email ? (
                <a href={`mailto:${email}`} className="font-medium underline underline-offset-2">
                  {email}
                </a>
              ) : (
                <Link href="/contact" className="font-medium underline underline-offset-2">
                  Contact SOJIP
                </Link>
              )}
            </span>
          </p>
        </div>
      </div>
    </div>
  );
}
