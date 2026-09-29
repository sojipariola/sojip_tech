"use client";

import { Suspense, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { AlertCircle, CheckCircle2, Loader2 } from "lucide-react";

import { Logo } from "@/components/shared/Logo";
import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api-client";
import { confirmEmailChange } from "@/lib/profile-api";

/**
 * Landing page for the link emailed to a NEW address. It waits for a click
 * instead of confirming on load: some email-security scanners open every link
 * in a message, and one that auto-confirmed would use up the single-use token
 * before the person ever saw it.
 */
function ConfirmEmailForm() {
  const token = useSearchParams().get("token") ?? "";
  const [state, setState] = useState<"ready" | "working" | "done" | "error">("ready");
  const [message, setMessage] = useState("");

  async function confirm() {
    setState("working");
    try {
      const r = await confirmEmailChange(token);
      setMessage(r.message);
      setState("done");
    } catch (e) {
      setMessage(e instanceof ApiError ? e.detail : "Something went wrong. Please try again.");
      setState("error");
    }
  }

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8">
      <Link href="/" className="inline-block mb-6">
        <Logo textClassName="text-2xl" />
      </Link>

      {state === "done" ? (
        <div className="text-center">
          <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto mb-4" />
          <h1 className="text-xl font-semibold tracking-tight text-slate-900 mb-2">Email updated</h1>
          <p className="text-sm text-slate-500 leading-relaxed mb-6">{message}</p>
          <Link href="/login" className="text-sm font-medium text-terracotta-600 hover:underline">
            Go to sign in
          </Link>
        </div>
      ) : !token ? (
        <div className="text-center">
          <AlertCircle className="w-10 h-10 text-red-500 mx-auto mb-4" />
          <h1 className="text-xl font-semibold text-slate-900 mb-2">This link is incomplete</h1>
          <p className="text-sm text-slate-500">
            Please use the full link from the email we sent.
          </p>
        </div>
      ) : (
        <>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
            Confirm your new email address
          </h1>
          <p className="mt-1.5 text-sm text-slate-500 leading-relaxed">
            Press the button to finish changing the email on your SOJIP account. From then on
            you&rsquo;ll sign in with this address.
          </p>
          {state === "error" && (
            <p className="mt-4 text-sm text-red-600 flex gap-2">
              <AlertCircle className="w-4 h-4 mt-0.5 shrink-0" /> {message}
            </p>
          )}
          <Button className="w-full mt-6" onClick={confirm} loading={state === "working"}>
            {state === "working" ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
            Confirm email address
          </Button>
          <p className="mt-4 text-xs text-slate-400">
            Didn&rsquo;t ask for this? Ignore the email &mdash; nothing changes unless you press the
            button.
          </p>
        </>
      )}
    </div>
  );
}

export default function ConfirmEmailPage() {
  return (
    <Suspense fallback={<Loader2 className="w-6 h-6 animate-spin text-slate-400 mx-auto" />}>
      <ConfirmEmailForm />
    </Suspense>
  );
}
