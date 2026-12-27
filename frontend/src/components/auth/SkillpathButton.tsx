"use client";

import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { apiFetch } from "@/lib/api-client";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8020/api/v1";

/**
 * "Continue with Sojip Skillpath": one account for www.sojip.tech and this site.
 * Shown only when the server has it switched on. On the sign-up page it stays
 * disabled until the Terms box is ticked, and passes that on, because a first
 * sign-in through Skillpath creates an account here.
 */
export function SkillpathButton({ acceptedTerms, disabled }: { acceptedTerms?: boolean; disabled?: boolean }) {
  const [enabled, setEnabled] = useState(false);
  useEffect(() => {
    apiFetch<{ enabled: boolean }>("/auth/skillpath/status")
      .then((s) => setEnabled(s.enabled))
      .catch(() => setEnabled(false));
  }, []);
  if (!enabled) return null;

  const label = "Continue with Sojip Skillpath";
  const href = `${API_URL}/auth/skillpath/start${acceptedTerms ? "?terms=1" : ""}`;
  return (
    <div className="mt-4">
      <div className="flex items-center gap-3 text-xs text-slate-400 my-4" aria-hidden="true">
        <span className="h-px flex-1 bg-slate-200" />or<span className="h-px flex-1 bg-slate-200" />
      </div>
      {disabled ? (
        <Button type="button" variant="outline" className="w-full" disabled>{label}</Button>
      ) : (
        <Button asChild variant="outline" className="w-full">
          <a href={href}>{label}</a>
        </Button>
      )}
      <p className="mt-2 text-xs text-slate-500 text-center">
        Use the account you have at www.sojip.tech.
      </p>
    </div>
  );
}

/** Fixed wording for the `?skillpath=` codes the server sends back. Never text from the URL. */
const MESSAGES: Record<string, string> = {
  cancelled: "Sign-in with Sojip Skillpath was cancelled.",
  expired: "That sign-in took too long or was started in another browser. Please try again.",
  failed: "We couldn't sign you in with Sojip Skillpath. Please try again.",
  moved: "Your account now belongs to another institution, but your projects are still in the old one. Contact support and we'll move them.",
  blocked: "This account can't sign in right now. Contact support if you think that's a mistake.",
  terms: "You're new here. Tick the box to accept the Terms and Privacy Policy, then continue with Sojip Skillpath.",
};

export function readSkillpathMessage(): { code: string; message: string } | null {
  if (typeof window === "undefined") return null;
  const params = new URLSearchParams(window.location.search);
  const code = params.get("skillpath");
  if (!code || !(code in MESSAGES)) return null;
  params.delete("skillpath");
  const rest = params.toString();
  history.replaceState(null, "", window.location.pathname + (rest ? `?${rest}` : ""));
  return { code, message: MESSAGES[code] };
}
