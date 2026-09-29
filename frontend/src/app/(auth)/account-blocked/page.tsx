"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Loader2 } from "lucide-react";

import { AccessBlockedNotice } from "@/components/auth/AccessBlockedNotice";
import { Logo } from "@/components/shared/Logo";
import { Button } from "@/components/ui/button";
import { clearBlockedNotice, isBlockCode, readBlockedNotice, type BlockedNotice } from "@/lib/api-client";

/**
 * Where people land when they were signed in and then found they can't be —
 * their institution was suspended, or their account deactivated. Before this
 * they were silently returned to the login page with no explanation.
 *
 * The wording comes from the server's own response, kept for this tab only
 * (never from the URL, which anyone could craft into a fake message on our domain);
 * with nothing stored we fall back to fixed wording for a recognised `reason`.
 */
function BlockedContent() {
  const reason = useSearchParams().get("reason");
  const [notice, setNotice] = useState<BlockedNotice | null>(null);
  const [ready, setReady] = useState(false);
  useEffect(() => {
    setNotice(readBlockedNotice());
    setReady(true);
  }, []);

  const code = notice?.code ?? (isBlockCode(reason) ? reason : null);

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8">
      <Link href="/" className="inline-block mb-6">
        <Logo textClassName="text-2xl" />
      </Link>
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 mb-1.5">
        You can&rsquo;t sign in right now
      </h1>
      <p className="text-sm text-slate-500 mb-6">You were signed out. Here&rsquo;s why.</p>

      {!ready ? (
        <Loader2 className="w-5 h-5 animate-spin text-slate-400" aria-label="Loading" />
      ) : code ? (
        <AccessBlockedNotice code={code} message={notice?.message} supportEmail={notice?.supportEmail} />
      ) : (
        <p className="text-sm text-slate-600">
          There&rsquo;s nothing to explain here. If you were signed out, try signing in again.
        </p>
      )}

      <Button asChild variant="outline" className="w-full mt-6">
        <Link href="/login" onClick={clearBlockedNotice}>
          Back to sign in
        </Link>
      </Button>
    </div>
  );
}

export default function AccountBlockedPage() {
  return (
    <Suspense fallback={<Loader2 className="w-6 h-6 animate-spin text-slate-400 mx-auto" />}>
      <BlockedContent />
    </Suspense>
  );
}
