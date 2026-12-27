"use client";

import { SkillpathOnly } from "@/components/auth/SkillpathOnly";
import { FormEvent, Suspense, useState } from "react";
import Link from "next/link";

import { Logo } from "@/components/shared/Logo";
import { useRouter, useSearchParams } from "next/navigation";
import { CheckCircle2, Eye, EyeOff, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/api-client";
import { resetPassword } from "@/lib/auth-api";

function ResetPasswordForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const token = searchParams.get("token") ?? "";

  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);

    if (newPassword.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords don't match.");
      return;
    }

    setSubmitting(true);
    try {
      await resetPassword({ token, new_password: newPassword });
      setDone(true);
      setTimeout(() => router.push("/login"), 2500);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Something went wrong. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  if (!token) {
    return (
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8 text-center">
        <h1 className="text-xl font-semibold tracking-tight text-slate-900 mb-2">
          Missing reset link
        </h1>
        <p className="text-sm text-slate-500 leading-relaxed mb-6">
          This page needs a reset token from the link in your email.
        </p>
        <Link
          href="/forgot-password"
          className="text-terracotta-600 hover:text-terracotta-700 font-medium text-sm"
        >
          Request a new reset link
        </Link>
      </div>
    );
  }

  if (done) {
    return (
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8 text-center">
        <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto mb-4" />
        <h1 className="text-xl font-semibold tracking-tight text-slate-900 mb-2">
          Password updated
        </h1>
        <p className="text-sm text-slate-500 leading-relaxed">
          Taking you to sign in&hellip;
        </p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8">
      <div className="mb-8">
        <Link href="/" className="inline-block mb-6">
          <Logo textClassName="text-2xl" />
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Set a new password
        </h1>
        <p className="mt-1.5 text-sm text-slate-500">
          Choose something you haven't used before.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="relative">
          <Input
            label="New password"
            name="new_password"
            type={showPassword ? "text" : "password"}
            placeholder="••••••••"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            autoComplete="new-password"
            required
          />
          <button
            type="button"
            onClick={() => setShowPassword((s) => !s)}
            className="absolute right-3 top-[38px] text-slate-400 hover:text-slate-600 transition"
            aria-label={showPassword ? "Hide password" : "Show password"}
          >
            {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
          </button>
        </div>

        <Input
          label="Confirm password"
          name="confirm_password"
          type={showPassword ? "text" : "password"}
          placeholder="••••••••"
          value={confirmPassword}
          onChange={(e) => setConfirmPassword(e.target.value)}
          autoComplete="new-password"
          required
        />

        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <Button type="submit" loading={submitting} className="w-full">
          {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : "Update password"}
        </Button>
      </form>
    </div>
  );
}

function ResetPasswordWithSuspense() {
  return (
    <Suspense fallback={<Loader2 className="w-6 h-6 animate-spin text-slate-400 mx-auto" />}>
      <ResetPasswordForm />
    </Suspense>
  );
}

/** With Sojip Skillpath sign-in on, this page lives on Skillpath (see SkillpathOnly). */
export default function ResetPasswordPage() {
  return <SkillpathOnly to="/forgot-password" fallback={<ResetPasswordWithSuspense />} />;
}
