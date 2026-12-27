"use client";

import { useEffect, useState, type ReactNode } from "react";
import { Loader2 } from "lucide-react";

import { Logo } from "@/components/shared/Logo";
import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";
import { SKILLPATH_URL } from "@/lib/links";
import { readSkillpathMessage } from "@/components/auth/SkillpathButton";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020/api/v1";

/** Where Studio's own sign-in page hands over: Skillpath, which sends the person back signed in.
 *  Skillpath's consent page shows Studio's Terms, so a first visit creates the account here. */
export const SKILLPATH_SIGN_IN = `${API_URL}/auth/skillpath/start?terms=1`;

/**
 * One login page for www.sojip.tech and this site. When Sojip Skillpath sign-in is switched
 * on, this site's own sign-in, sign-up and password pages send people to Skillpath instead
 * (`to`: "sign-in" goes through single sign-on and comes back signed in; a path such as
 * "/forgot-password" opens that page on Skillpath). When it's off (local development, a
 * site without Skillpath), `fallback` (the page's own form) is shown as before.
 *
 * Coming back from Skillpath with a problem (`?skillpath=…`), it explains and waits for a
 * click instead of redirecting straight back, so a failure can never loop.
 */
export function SkillpathOnly({ fallback, to = "sign-in" }: { fallback: ReactNode; to?: string }) {
  const [mode, setMode] = useState<"checking" | "local" | "skillpath">("checking");
  const [problem, setProblem] = useState<string | null>(null);
  const target = to === "sign-in" ? SKILLPATH_SIGN_IN : `${SKILLPATH_URL}${to}`;

  useEffect(() => {
    const message = readSkillpathMessage();
    apiFetch<{ enabled: boolean }>("/auth/skillpath/status")
      .then((s) => {
        if (!s.enabled) return setMode("local");
        setMode("skillpath");
        if (message) setProblem(message.message);
        else window.location.replace(target);
      })
      .catch(() => setMode("local"));
  }, [target]);

  if (mode === "local") return <>{fallback}</>;
  return (
    <div className="text-center">
      <div className="flex justify-center mb-6">
        <Logo />
      </div>
      {problem ? (
        <>
          <h1 className="text-xl font-semibold text-slate-900 mb-2">Sign in with Sojip Skillpath</h1>
          <p className="text-sm text-red-700 mb-6" role="alert">{problem}</p>
          <Button asChild className="w-full">
            <a href={target}>Continue with Sojip Skillpath</a>
          </Button>
        </>
      ) : (
        <>
          <p className="text-sm text-slate-500 flex items-center justify-center gap-2" role="status">
            <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />
            {mode === "checking" ? "One moment…" : "Taking you to Sojip Skillpath…"}
          </p>
          {mode === "skillpath" && (
            <p className="mt-4 text-xs text-slate-500">
              SOJIP Studio uses your Sojip Skillpath account (www.sojip.tech): one sign-in for both.{" "}
              <a href={target} className="underline">Continue</a>
            </p>
          )}
        </>
      )}
    </div>
  );
}
