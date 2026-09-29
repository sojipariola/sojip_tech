"use client";

import { FOUNDING_SCHOOLS_NOTE, PAYMENTS_ENABLED } from "@/lib/launch";
import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Check, Crown, Loader2, Sparkles } from "lucide-react";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import clsx from "clsx";

import { Plan, formatPrice, limitLabel, listPublicPlans } from "@/lib/billing-api";

const CARD_META: Record<
  string,
  { accent: string; badge: string | null; cta: string }
> = {
  free: {
    accent: "border-slate-200",
    badge: null,
    cta: "Start free",
  },
  pro: {
    accent: "border-terracotta-300",
    badge: "Most popular",
    cta: PAYMENTS_ENABLED ? "Upgrade to Pro" : "Join the pilot",
  },
  institution: {
    accent: "border-emerald-300",
    badge: "For schools",
    cta: "Talk to us",
  },
};

const LIMIT_KEYS: { key: string; label: string }[] = [
  { key: "projects", label: "Projects" },
  { key: "ai_calls_per_day", label: "AI Mentor calls / day" },
  { key: "deployments", label: "Deployments" },
  { key: "peer_validations", label: "Peer validations per gate" },
];

const FEATURE_KEYS: { key: string; label: string }[] = [
  { key: "games", label: "Focus games" },
  { key: "teacher_notes", label: "Teacher notes" },
];

const INTERVALS = ["week", "month", "year"] as const;
type Interval = (typeof INTERVALS)[number];
const INTERVAL_LABEL: Record<Interval, string> = {
  week: "Weekly",
  month: "Monthly",
  year: "Annually",
};

type PlanGroup = {
  group: string;
  // The variant currently used for name/description/limits — identical
  // across all intervals of the same group, so any one will do.
  representative: Plan;
  byInterval: Partial<Record<Interval, Plan>>;
};

function groupPlans(plans: Plan[]): PlanGroup[] {
  const groups = new Map<string, PlanGroup>();
  for (const plan of plans) {
    if (!groups.has(plan.plan_group)) {
      groups.set(plan.plan_group, {
        group: plan.plan_group,
        representative: plan,
        byInterval: {},
      });
    }
    const g = groups.get(plan.plan_group)!;
    if (INTERVALS.includes(plan.billing_interval as Interval)) {
      g.byInterval[plan.billing_interval as Interval] = plan;
    }
  }
  // free < pro < institution, matching each group's own sort_order
  return Array.from(groups.values()).sort(
    (a, b) => a.representative.sort_order - b.representative.sort_order
  );
}

export default function PricingPage() {
  const [plans, setPlans] = useState<Plan[]>([]);
  const [loading, setLoading] = useState(true);
  const [interval, setInterval] = useState<Interval>("month");

  useEffect(() => {
    listPublicPlans()
      .then(setPlans)
      .catch(() => setPlans([]))
      .finally(() => setLoading(false));
  }, []);

  const groups = useMemo(() => groupPlans(plans), [plans]);

  return (
    <main className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand logoHref="/" showBack={false} />
          <Link
            href="/dashboard"
            className="text-sm text-slate-600 hover:text-slate-900"
          >
            Sign in
          </Link>
        </div>
      </header>

      <section className="max-w-6xl mx-auto px-6 py-16">
        <div className="text-center max-w-2xl mx-auto mb-8">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-terracotta-50 border border-terracotta-200 text-terracotta-700 text-xs font-medium mb-4">
            <Sparkles className="w-3.5 h-3.5" />
            {PAYMENTS_ENABLED ? "Pick the plan that fits" : "Pilot — everything is free right now"}
          </div>
          <h1 className="text-4xl font-bold tracking-tight text-slate-900 mb-3">
            Simple, honest pricing
          </h1>
          <p className="text-slate-500">
            Every plan unlocks the full seven-phase journey. Plans differ in
            how much you can build and how much guidance you get. Pro and
            Institution are billed weekly, monthly, or annually — pick
            whatever matches your commitment.
          </p>
          {!PAYMENTS_ENABLED && (
            <p
              role="note"
              className="mt-5 rounded-lg border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900 text-left"
            >
              <strong>We&rsquo;re in a pilot.</strong> Nothing is charged and no payment details are
              collected &mdash; every plan is free while we learn from early users. The prices below
              are what paid plans are planned to cost; we&rsquo;ll tell you before anything changes.
            </p>
          )}
        </div>

        {/* Billing interval toggle — applies to Pro and Institution; Free has no interval */}
        <div className="flex justify-center mb-12">
          <div className="inline-flex items-center bg-white border border-slate-200 rounded-full p-1">
            {INTERVALS.map((i) => (
              <button
                key={i}
                onClick={() => setInterval(i)}
                className={clsx(
                  "px-4 py-1.5 rounded-full text-sm font-medium transition",
                  interval === i
                    ? "bg-terracotta-600 text-white"
                    : "text-slate-600 hover:text-slate-900"
                )}
              >
                {INTERVAL_LABEL[i]}
                {i === "year" && (
                  <span
                    className={clsx(
                      "ml-1.5 text-[10px]",
                      interval === i ? "text-terracotta-100" : "text-emerald-600"
                    )}
                  >
                    save 20%+
                  </span>
                )}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="flex items-center justify-center py-24">
            <Loader2 className="w-6 h-6 animate-spin text-slate-400" />
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
            {groups.map(({ group, representative, byInterval }) => {
              const meta = CARD_META[group] || CARD_META.free;
              const isInstitution = group === "institution";
              const isFree = group === "free";
              // Free has no interval variants — always show the
              // representative row itself. Paid tiers show whichever
              // interval is currently toggled, falling back to monthly
              // if that specific interval somehow isn't available.
              const displayed = isFree
                ? representative
                : byInterval[interval] ?? byInterval.month ?? representative;

              return (
                <div
                  key={group}
                  className={clsx(
                    "relative bg-white border-2 rounded-2xl p-6 flex flex-col",
                    meta.accent
                  )}
                >
                  {meta.badge && (
                    <div
                      className={clsx(
                        "absolute -top-3 left-6 inline-flex items-center gap-1 text-[10px] uppercase tracking-wider font-semibold px-2.5 py-1 rounded-full",
                        isInstitution
                          ? "bg-emerald-500 text-white"
                          : "bg-terracotta-500 text-white"
                      )}
                    >
                      {isInstitution && <Crown className="w-3 h-3" />}
                      {meta.badge}
                    </div>
                  )}

                  <div className="mb-6">
                    <h2 className="text-xl font-bold text-slate-900 mb-1">
                      {displayed.name}
                    </h2>
                    <p className="text-sm text-slate-500 min-h-[40px]">
                      {displayed.description}
                    </p>
                  </div>

                  <div className="mb-6">
                    <div className="text-3xl font-bold tracking-tight text-slate-900">
                      {formatPrice(displayed)}
                    </div>
                    {!isFree && (
                      <div className="text-xs text-slate-400 mt-1">
                        billed {INTERVAL_LABEL[displayed.billing_interval as Interval]?.toLowerCase()}
                      </div>
                    )}
                  </div>

                  <ul className="space-y-2 mb-6 flex-1">
                    {LIMIT_KEYS.map((row) => (
                      <li
                        key={row.key}
                        className="flex items-center justify-between text-sm"
                      >
                        <span className="text-slate-600">{row.label}</span>
                        <span className="font-medium text-slate-900">
                          {limitLabel(displayed.limits?.[row.key])}
                        </span>
                      </li>
                    ))}
                    {FEATURE_KEYS.map((row) => {
                      const on = displayed.limits?.[row.key] === true;
                      return (
                        <li
                          key={row.key}
                          className="flex items-center justify-between text-sm"
                        >
                          <span className="text-slate-600">{row.label}</span>
                          {on ? (
                            <Check
                              className="w-4 h-4 text-emerald-500"
                              strokeWidth={3}
                            />
                          ) : (
                            <span className="text-xs text-slate-300">—</span>
                          )}
                        </li>
                      );
                    })}
                  </ul>

                  <Link
                    href={isInstitution ? "/contact" : "/register"}
                    className={clsx(
                      "block text-center px-4 py-2.5 rounded-lg text-sm font-medium transition",
                      isInstitution
                        ? "border border-emerald-300 text-emerald-800 hover:bg-emerald-50"
                        : group === "pro"
                        ? "bg-terracotta-600 text-white hover:bg-terracotta-700"
                        : "bg-slate-900 text-white hover:bg-slate-800"
                    )}
                  >
                    {meta.cta}
                  </Link>
                </div>
              );
            })}
          </div>
        )}

        {FOUNDING_SCHOOLS_NOTE && (
          <p className="text-center text-xs text-slate-400 mt-10">{FOUNDING_SCHOOLS_NOTE}</p>
        )}
      </section>
    </main>
  );
}
