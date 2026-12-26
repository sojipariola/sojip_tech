"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Loader2 } from "lucide-react";

import { Logo } from "@/components/shared/Logo";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api-client";
import { useAuthStore } from "@/store/authStore";

/**
 * Last step of "Continue with Sojip Skillpath". The server sends the browser here
 * with a one-time code (good for 60 seconds) that we swap for a session, so the
 * session token itself never appears in an address.
 */
export default function SkillpathFinishPage() {
  const router = useRouter();
  const loginWithSkillpathCode = useAuthStore((s) => s.loginWithSkillpathCode);
  const [error, setError] = useState<string | null>(null);
  const started = useRef(false);

  useEffect(() => {
    if (started.current) return;
    started.current = true;
    const code = new URLSearchParams(window.location.search).get("code");
    history.replaceState(null, "", window.location.pathname);
    if (!code) {
      setError("This sign-in link is incomplete. Please continue with Sojip Skillpath again.");
      return;
    }
    loginWithSkillpathCode(code)
      .then(() => router.replace("/dashboard"))
      .catch((e) =>
        setError(e instanceof ApiError ? e.detail : "Something went wrong. Please try again."),
      );
  }, [loginWithSkillpathCode, router]);

  return (
    <div className="text-center">
      <div className="flex justify-center mb-6">
        <Logo />
      </div>
      {error ? (
        <>
          <h1 className="text-xl font-semibold text-slate-900 mb-2">Couldn&apos;t sign you in</h1>
          <p className="text-sm text-red-700 mb-6" role="alert">{error}</p>
          <Button asChild className="w-full">
            <Link href="/login">Back to sign in</Link>
          </Button>
        </>
      ) : (
        <p className="text-sm text-slate-500 flex items-center justify-center gap-2">
          <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" /> Signing you in…
        </p>
      )}
    </div>
  );
}
