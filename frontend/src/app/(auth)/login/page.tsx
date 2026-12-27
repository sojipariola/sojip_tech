"use client";

import { SkillpathOnly } from "@/components/auth/SkillpathOnly";
import { FormEvent, useEffect, useState } from "react";
import Link from "next/link";

import { Logo } from "@/components/shared/Logo";
import { useRouter } from "next/navigation";
import { Eye, EyeOff } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { AccessBlockedNotice } from "@/components/auth/AccessBlockedNotice";
import { readSkillpathMessage, SkillpathButton } from "@/components/auth/SkillpathButton";
import { ApiError, isBlockCode, type BlockedNotice } from "@/lib/api-client";
import { getPublicTenants, type TenantOption } from "@/lib/tenant-api";
import { useAuthStore } from "@/store/authStore";

function LoginForm() {
  const router = useRouter();
  const { login, loading, user, initialized } = useAuthStore();

  const [tenantSlug, setTenantSlug] = useState("alpha");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // Right password, but the institution is suspended / the account deactivated:
  // that gets an explanation, not the generic red error.
  const [blocked, setBlocked] = useState<BlockedNotice | null>(null);

  const [tenantOptions, setTenantOptions] = useState<TenantOption[]>([]);
  const [tenantsLoaded, setTenantsLoaded] = useState(false);

  // If the fetch fails (backend unreachable, etc.), tenantOptions stays
  // empty and the form falls back to free-text entry below — login
  // should never be MORE broken than it was before this dropdown existed.
  useEffect(() => {
    getPublicTenants()
      .then((options) => {
        setTenantOptions(options);
        if (options.length > 0 && !options.some((o) => o.slug === tenantSlug)) {
          setTenantSlug(options[0].slug);
        }
      })
      .catch(() => setTenantOptions([]))
      .finally(() => setTenantsLoaded(true));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Back from "Continue with Sojip Skillpath" with a problem to explain.
  useEffect(() => {
    const sso = readSkillpathMessage();
    if (sso) setError(sso.message);
  }, []);

  // If already logged in, redirect
  useEffect(() => {
    if (initialized && user) {
      router.push("/dashboard");
    }
  }, [initialized, user, router]);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setBlocked(null);
    try {
      await login(tenantSlug, email, password);
      router.push("/dashboard");
    } catch (err) {
      if (err instanceof ApiError && isBlockCode(err.code)) {
        setBlocked({ code: err.code, message: err.detail, supportEmail: err.supportEmail ?? null });
      } else if (err instanceof ApiError) {
        setError(err.detail);
      } else {
        setError("Something went wrong. Please try again.");
      }
    }
  }

  return (
    <div className="bg-white rounded-2xl shadow-sm border border-slate-200 p-8">
      {/* Header */}
      <div className="mb-8">
        <Link href="/" className="inline-block mb-6">
          <Logo textClassName="text-2xl" />
        </Link>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Welcome back
        </h1>
        <p className="mt-1.5 text-sm text-slate-500">
          Sign in to continue your journey.
        </p>
      </div>

      {/* Form */}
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

        <div className="relative">
          <Input
            label="Password"
            name="password"
            type={showPassword ? "text" : "password"}
            placeholder="••••••••"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            autoComplete="current-password"
            required
          />
          <button
            type="button"
            onClick={() => setShowPassword((s) => !s)}
            className="absolute right-3 top-[38px] text-slate-400 hover:text-slate-600 transition"
            aria-label={showPassword ? "Hide password" : "Show password"}
          >
            {showPassword ? (
              <EyeOff className="w-4 h-4" />
            ) : (
              <Eye className="w-4 h-4" />
            )}
          </button>
        </div>

        {blocked && (
          <AccessBlockedNotice code={blocked.code} message={blocked.message} supportEmail={blocked.supportEmail} />
        )}

        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2.5 text-sm text-red-700">
            {error}
          </div>
        )}

        <Button type="submit" loading={loading} className="w-full">
          Sign in
        </Button>
      </form>

      <SkillpathButton />

      {/* Footer links */}
      <div className="mt-6 flex items-center justify-between text-sm">
        <Link
          href="/register"
          className="text-terracotta-600 hover:text-terracotta-700 font-medium"
        >
          Create account
        </Link>
        <Link
          href="/forgot-password"
          className="text-slate-500 hover:text-slate-700"
        >
          Forgot password?
        </Link>
      </div>

      {/* Demo hint */}
      {process.env.NODE_ENV === "development" && (
        <div className="mt-8 pt-6 border-t border-slate-100">
          <p className="text-xs text-slate-400 mb-2 font-medium uppercase tracking-wide">
            Demo credentials
          </p>
          <div className="space-y-1 text-xs font-mono text-slate-500">
            <div>alpha / teacher@alpha.edu / password123</div>
            <div>beta / innovator@beta.io / password123</div>
          </div>
        </div>
      )}
    </div>
  );
}

/** With Sojip Skillpath sign-in on, this page lives on Skillpath (see SkillpathOnly). */
export default function LoginPage() {
  return <SkillpathOnly to="sign-in" fallback={<LoginForm />} />;
}
