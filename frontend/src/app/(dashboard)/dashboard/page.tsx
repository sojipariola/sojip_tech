"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { Plus, LogOut, ArrowRight, Gamepad2, BookOpen, Lightbulb } from "lucide-react";

import { Button } from "@/components/ui/button";
import { apiFetch, ApiError } from "@/lib/api-client";
import { useAuthStore } from "@/store/authStore";
import { getGitHubStatus } from "@/lib/github-api";
import { Github } from "lucide-react";
import { PHASE_LABEL, PHASE_ORDER, phaseLabel } from "@/lib/phases";
import { PlanBadge } from "@/components/billing/PlanBadge";
import { Avatar } from "@/components/shared/Avatar";
import { Logo } from "@/components/shared/Logo";
import { SKILLPATH_URL } from "@/lib/links";
import { NotificationBell } from "@/components/shared/NotificationBell";

type Project = {
  id: string;
  name: string;
  slug: string;
  description: string | null;
  current_phase: string;
  tier: string;
  owner_id: string;
  owner_name: string | null;
};

const TIER_ORDER = ["beginner", "intermediate", "advanced", "professional", "expert"] as const;
const TIER_LABEL: Record<string, string> = {
  beginner: "Beginner",
  intermediate: "Intermediate",
  advanced: "Advanced",
  professional: "Professional",
  expert: "Expert",
};

export default function DashboardPage() {
  const { user, logout } = useAuthStore();
  const [projects, setProjects] = useState<Project[]>([]);
  const [githubConnected, setGithubConnected] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  async function loadProjects() {
    setLoading(true);
    setError(null);
    try {
      const data = await apiFetch<Project[]>("/projects");
      setProjects(data);
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Couldn't load your projects.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadProjects();
    let cancelled = false;
    getGitHubStatus()
      .then((s) => {
        if (!cancelled) setGithubConnected(s.connected);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  return (
    <div className="min-h-screen">
      {/* Top nav */}
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <Link href="/dashboard" className="inline-block">
            <Logo textClassName="text-xl" markClassName="w-6 h-6" />
          </Link>
          <div className="flex items-center gap-4">
            <PlanBadge />

            {user?.role === "admin" && (
              <Link
                href="/admin/billing"
                className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-900 text-white hover:bg-slate-800 transition"
                title="Manage plans"
              >
                Admin
              </Link>
            )}

            {/* Teacher notes link — teachers and admins only */}
            {(user?.role === "teacher" || user?.role === "admin") && (
              <Link
                href="/settings/teacher-notes"
                className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 hover:bg-slate-200 transition"
                title="Write teacher notes for each phase"
              >
                Notes
              </Link>
            )}

            {/* Institution admin: manage people and how they join */}
            {user?.role === "admin" && (
              <Link
                href="/admin/users"
                className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 hover:bg-slate-200 transition"
                title="Create accounts, set roles, control how people join"
              >
                People
              </Link>
            )}

            {/* SOJIP operators only: every institution, plans, provisioning */}
            {user?.is_platform_admin && (
              <Link
                href="/platform"
                className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-terracotta-50 text-terracotta-700 border border-terracotta-200 hover:bg-terracotta-100 transition"
                title="Platform console — all institutions"
              >
                Platform
              </Link>
            )}

            {/* Student roster + push-project — teachers and admins only */}
            {(user?.role === "teacher" || user?.role === "admin") && (
              <Link
                href="/students"
                className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 hover:bg-slate-200 transition"
                title="View students and push projects to them"
              >
                Students
              </Link>
            )}

            {/* Peer review queue — students only; teachers/admins see everything already */}
            {user?.role === "student" && (
              <Link
                href="/review"
                className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 hover:bg-slate-200 transition"
                title="Review classmates' ideas awaiting peer validation"
              >
                Review
              </Link>
            )}

            <Link
              href={`/games/${projects[0]?.current_phase ?? "idea"}`}
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 hover:bg-slate-200 transition"
              title="Quick quiz on what actually gets checked at each gate"
            >
              <Gamepad2 className="w-3.5 h-3.5" />
              Phase Rush
            </Link>

            <Link
              href="/project-ideas"
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 hover:bg-slate-200 transition"
              title="Real problems you could take on as a project"
            >
              <Lightbulb className="w-3.5 h-3.5" />
              Ideas
            </Link>

            <a
              href={SKILLPATH_URL}
              className="hidden sm:inline-flex items-center gap-1.5 whitespace-nowrap px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 hover:bg-slate-200 transition"
              title="Sojip Skillpath: learning roadmaps for your career, on www.sojip.tech"
            >
              Skillpath ↗
            </a>

            <Link
              href="/resources"
              className="hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 hover:bg-slate-200 transition"
              title="Curriculum guides for the stack you're building with"
            >
              <BookOpen className="w-3.5 h-3.5" />
              Resources
            </Link>

            <Link
              href="/settings/github"
              className={
                githubConnected
                  ? "hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-emerald-50 text-emerald-700 border border-emerald-200 hover:bg-emerald-100 transition"
                  : "hidden sm:inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium bg-slate-100 text-slate-600 border border-slate-200 hover:bg-slate-200 transition"
              }
              title={githubConnected ? "GitHub connected" : "Connect your GitHub account"}
            >
              <Github className="w-3.5 h-3.5" />
              {githubConnected ? "GitHub" : "Connect GitHub"}
            </Link>

            <NotificationBell />

            <Link
              href="/profile"
              className="flex items-center gap-2.5 hover:opacity-80 transition"
              title="Your profile"
            >
              <Avatar name={user?.full_name ?? "?"} avatarUrl={user?.avatar_url} size="sm" />
              <div className="text-right hidden sm:block">
                <div className="text-sm font-medium text-slate-900">
                  {user?.full_name}
                </div>
                <div className="text-xs text-slate-500 capitalize">
                  {user?.role} · {user?.skill_tier}
                </div>
              </div>
            </Link>
            <Button variant="ghost" onClick={logout} aria-label="Sign out">
              <LogOut className="w-4 h-4" />
            </Button>
          </div>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-10">
        {/* Page header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900">
              Your projects
            </h1>
            <p className="mt-1.5 text-slate-500">
              Every project walks the seven phases from Idea to Maintenance.
            </p>
          </div>
          <Link href="/dashboard/new">
            <Button>
              <Plus className="w-4 h-4" />
              New project
            </Button>
          </Link>
        </div>

        {/* States */}
        {loading && (
          <div className="text-slate-500 text-sm">Loading projects…</div>
        )}

        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700 flex items-center justify-between gap-4">
            <span>{error}</span>
            <button
              onClick={loadProjects}
              className="shrink-0 font-medium underline decoration-red-300 hover:decoration-red-500 transition"
            >
              Try again
            </button>
          </div>
        )}

        {!loading && !error && projects.length === 0 && (
          <div className="text-center py-14 px-6 border border-dashed border-slate-300 rounded-xl bg-white">
            <h2 className="text-lg font-semibold text-slate-900">Start your first project</h2>
            <p className="text-slate-600 mt-1 mb-5 max-w-lg mx-auto">
              Bring your own idea, or find one worth building. Either way, the AI mentor
              helps you at every step.
            </p>
            <Link href="/dashboard/new">
              <Button>
                <Plus className="w-4 h-4" />
                Create your own project
              </Button>
            </Link>
            <form
              action="/project-ideas"
              method="get"
              role="search"
              className="mt-6 flex flex-col sm:flex-row gap-2 justify-center max-w-md mx-auto"
            >
              <label htmlFor="idea-search" className="sr-only">Search project ideas</label>
              <input
                id="idea-search"
                name="q"
                type="search"
                placeholder="Or search ideas: health, school, water…"
                className="flex-1 h-10 rounded-lg border border-slate-300 px-3 text-sm focus:outline-none focus:ring-2 focus:ring-terracotta-500"
              />
              <Button type="submit" variant="outline">
                <Lightbulb className="w-4 h-4" />
                Find an idea
              </Button>
            </form>
          </div>
        )}

        {/* Grid */}
        {!loading && projects.length > 0 && (
          <ProjectsDisplay
            projects={projects}
            freeform={user?.role === "innovator" || user?.skill_tier === "expert"}
          />
        )}
      </main>
    </div>
  );
}

function ProjectsDisplay({
  projects,
  freeform,
}: {
  projects: Project[];
  freeform: boolean;
}) {
  if (freeform) {
    // Experts and innovators aren't boxed into the fixed tier
    // structure — their dashboard stays a single flat grid, same as
    // it's always been, so they can organize their own work as they
    // see fit rather than having a progression imposed on them.
    return (
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
        {projects.map((p) => (
          <ProjectCard key={p.id} p={p} />
        ))}
      </div>
    );
  }

  const byTier = new Map<string, Project[]>();
  for (const p of projects) {
    const tier = TIER_ORDER.includes(p.tier as (typeof TIER_ORDER)[number]) ? p.tier : "beginner";
    if (!byTier.has(tier)) byTier.set(tier, []);
    byTier.get(tier)!.push(p);
  }

  return (
    <div className="space-y-8">
      {TIER_ORDER.filter((tier) => byTier.has(tier)).map((tier) => (
        <div key={tier}>
          <div className="flex items-center gap-2 mb-3">
            <h2 className="text-sm font-semibold uppercase tracking-wide text-slate-500">
              {TIER_LABEL[tier]}
            </h2>
            <span className="text-xs text-slate-400">
              {byTier.get(tier)!.length}
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {byTier.get(tier)!.map((p) => (
              <ProjectCard key={p.id} p={p} />
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}

function ProjectCard({ p }: { p: Project }) {
  return (
    <div className="group bg-white border border-slate-200 rounded-xl p-5 hover:border-terracotta-300 hover:shadow-sm transition">
      <Link href={`/projects/${p.slug}/${p.current_phase}`} className="block">
        <div className="flex items-start justify-between mb-3">
          <span className="phase-chip">{phaseLabel(p.current_phase)}</span>
          <ArrowRight className="w-4 h-4 text-slate-300 group-hover:text-terracotta-500 transition" />
        </div>
        <h3 className="font-semibold text-slate-900 mb-1 group-hover:text-terracotta-700 transition">
          {p.name}
        </h3>
        {p.owner_name && (
          <p className="text-xs text-slate-400 mb-1">by {p.owner_name}</p>
        )}
        {p.description && (
          <p className="text-sm text-slate-500 line-clamp-2">{p.description}</p>
        )}
      </Link>

      {/* Phase jump links */}
      <div className="mt-4 pt-3 border-t border-slate-100 flex flex-wrap items-center gap-1">
        {PHASE_ORDER.map((phase) => (
          <Link
            key={phase}
            href={`/projects/${p.slug}/${phase}`}
            className="text-[10px] px-2 py-0.5 rounded text-slate-500 hover:bg-terracotta-50 hover:text-terracotta-700 transition uppercase tracking-wide font-medium"
          >
            {PHASE_LABEL[phase]}
          </Link>
        ))}
        <Link
          href={`/games/${p.current_phase}`}
          className="ml-auto inline-flex items-center gap-1 text-[10px] px-2 py-0.5 rounded text-terracotta-600 hover:bg-terracotta-50 transition uppercase tracking-wide font-medium"
          title={`Phase Rush for ${phaseLabel(p.current_phase)}`}
        >
          <Gamepad2 className="w-3 h-3" />
          Rush
        </Link>
      </div>
    </div>
  );
}
