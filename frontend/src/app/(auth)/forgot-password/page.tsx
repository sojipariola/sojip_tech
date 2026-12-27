"use client";

import { SkillpathOnly } from "@/components/auth/SkillpathOnly";
import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";

import { Logo } from "@/components/shared/Logo";
import { CheckCircle2, Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ApiError } from "@/lib/api-client";
import { forgotPassword } from "@/lib/auth-api";
import { getPublicTenants, type TenantOption } from "@/lib/tenant-api";

function ForgotPasswordForm() {
  const [tenantSlug, setTenantSlug] = useState("");
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submitted, setSubmitted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [tenantOptions, setTenantOptions] = useState<TenantOption[]>([]);
  const [tenantsLoaded, setTenantsLoaded] = useState(false);

  useEffect(() => {
    getPublicTenants()
      .then((options) => {
        setTenantOptions(options);
        if (options.length > 0) setTenantSlug(options[0].slug);
      })
      .catch(() => setTenantOptions([]))
      .finally(() => setTenantsLoaded(true));
  }, []);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await forgotPassword({ tenant_slug: tenantSlug, email });
      setSubmitted(true);
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Something went wrong. Please try again.");
    } finally {
      setSubmitting(false);
    }
  }

  if (submitted) {
    return (
      <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8 text-center">
        <CheckCircle2 className="w-10 h-10 text-emerald-500 mx-auto mb-4" />
        <h1 className="text-xl font-semibold tracking-tight text-slate-900 mb-2">
          Check your email
        </h1>
        <p className="text-sm text-slate-500 leading-relaxed mb-6">
          If an account exists for that email at that institution, a password
          reset link is on its way. It expires in 1 hour.
        </p>
        <Link
          href="/login"
          className="text-terracotta-600 hover:text-terracotta-700 font-medium text-sm"
        >
          Back to sign in
        </Link>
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
          Reset your password
        </h1>
        <p className="mt-1.5 text-sm text-slate-500">
          We'll email you a link to set a new one.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-4">
        {tenantOptions.length > 0 ? (
          <div className="space-y-1.5">
            <label className="block text-sm font-medium text-slate-700">
              Institution
            </label>
            <Select value={tenantSlug} onValueChange={setTenantSlug}>
              <SelectTrigger className="h-auto w-full rounded-lg border-slate-300 bg-white px-3.5 py-2.5 text-slate-900 focus:ring-2 focus:ring-terracotta-500/40 focus:border-terracotta-500">
                <SelectValue placeholder="Choose your institution" />
              </SelectTrigger>
              <SelectContent>
                {tenantOptions.map((t) => (
                  <SelectItem key={t.slug} value={t.slug}>
                    {t.name}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>
        ) : (
          <Input
            label="Institution"
            name="tenant_slug"
            placeholder="alpha"
            value={tenantSlug}
            onChange={(e) => setTenantSlug(e.target.value)}
            autoComplete="organization"
            required
          />
        )}
        {tenantsLoaded && tenantOptions.length === 0 && (
          <p className="text-xs text-slate-400 -mt-2">
            Couldn't load the institution list — type your institution's slug directly.
          </p>
        )}

        <Input
          label="Email"
          name="email"
          type="email"
          placeholder="you@institution.edu"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          autoComplete="email"
          required
        />

        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <Button type="submit" loading={submitting} className="w-full">
          {submitting ? <Loader2 className="w-4 h-4 animate-spin" /> : "Send reset link"}
        </Button>
      </form>

      <div className="mt-6 text-center text-sm">
        <Link href="/login" className="text-slate-500 hover:text-slate-700">
          Back to sign in
        </Link>
      </div>
    </div>
  );
}

/** With Sojip Skillpath sign-in on, this page lives on Skillpath (see SkillpathOnly). */
export default function ForgotPasswordPage() {
  return <SkillpathOnly to="/forgot-password" fallback={<ForgotPasswordForm />} />;
}
