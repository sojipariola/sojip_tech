import {
  ArrowRight,
  BookOpen,
  Bot,
  Gamepad2,
  GitBranch,
  Rocket,
  ShieldCheck,
  Sparkles,
  Users,
} from "lucide-react";
import Link from "next/link";

import { Logo } from "@/components/shared/Logo";
import { SKILLPATH_URL } from "@/lib/links";
import { PHASE_LABEL_LONG, PHASE_ORDER, type PhaseId } from "@/lib/phases";

const PHASE_BLURB: Record<PhaseId, string> = {
  idea: "A Lean Canvas, reviewed by at least 3 peers who haven't seen it yet.",
  plan: "A task graph reduced to a real critical path — no cycles allowed.",
  blueprint: "A system diagram: concrete tech stack, auth and rate limits marked.",
  scaffold: "A generated repo that matches the Blueprint and actually boots.",
  development: "Commits reviewed against the Blueprint as you build.",
  deployment: "A live URL whose health endpoint actually returns healthy.",
  maintenance: "An honest retrospective and an accurately-severed changelog.",
};

const FEATURES = [
  {
    icon: ShieldCheck,
    title: "Phase-gated, not vibes-gated",
    body:
      "Seven phases, each with a real gate — automated rule-checks plus an AI critique — so a project can't look finished without having done the thinking underneath.",
  },
  {
    icon: Bot,
    title: "An AI Mentor at every gate",
    body:
      "Specific, actionable feedback tied to what that phase's gate actually checks — never a bare \u201Ctry again.\u201D",
  },
  {
    icon: Users,
    title: "Peer validation, built in",
    body:
      "Ideas get reviewed by classmates who haven't seen them yet — a closer stand-in for a real stranger than you or an AI that already knows your framing.",
  },
  {
    icon: GitBranch,
    title: "One-click scaffolding",
    body:
      "Generate a starter repo matching your Blueprint's tech stack, pushed straight to GitHub once you've connected your account.",
  },
  {
    icon: Rocket,
    title: "Deployment that means something",
    body:
      "\u201CDeployed\u201D means the health endpoint actually answered — not that a build finished and a frontend loaded.",
  },
  {
    icon: BookOpen,
    title: "Teacher Notes & Resource Library",
    body:
      "Phase-by-phase guidance from your own teacher, plus a full curriculum library covering the stack you're actually building with.",
  },
];

export default function HomePage() {
  const jsonLd = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: "SOJIP",
    applicationCategory: "EducationalApplication",
    operatingSystem: "Web",
    description:
      "A phase-gated project workspace that turns abstract ideas into " +
      "deployable software through seven disciplined phases, an AI " +
      "Mentor, peer validation, and teacher-guided review at every gate.",
    url: "https://sojip.com",
    offers: {
      "@type": "Offer",
      price: "0",
      priceCurrency: "USD",
      description: "Free tier for individual students exploring SOJIP.",
    },
  };

  return (
    <main className="min-h-screen">
      <script
        type="application/ld+json"
        // eslint-disable-next-line react/no-danger
        dangerouslySetInnerHTML={{ __html: JSON.stringify(jsonLd) }}
      />
      <header className="border-b border-slate-200 bg-white/80 backdrop-blur sticky top-0 z-10">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <Logo textClassName="text-2xl" />
          <nav aria-label="Main" className="flex items-center gap-6 text-sm">
            <Link href="#features" className="text-slate-600 hover:text-slate-900">
              Features
            </Link>
            <Link href="#phases" className="text-slate-600 hover:text-slate-900">
              How it works
            </Link>
            <Link href="/pricing" className="text-slate-600 hover:text-slate-900">
              Pricing
            </Link>
            <a
              href={SKILLPATH_URL}
              className="text-slate-600 hover:text-slate-900"
              title="Sojip Skillpath: learning roadmaps for your career"
            >
              Skillpath
            </a>
            <Link href="/login" className="text-slate-600 hover:text-slate-900">
              Sign in
            </Link>
            <Link
              href="/register"
              className="bg-terracotta-600 text-white px-4 py-2 rounded-lg hover:bg-terracotta-700 transition"
            >
              Get started
            </Link>
          </nav>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-6xl mx-auto px-6 py-24">
        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-terracotta-50 border border-terracotta-200 text-terracotta-700 text-xs font-medium mb-6">
            <Sparkles className="w-3.5 h-3.5" />
            Phase-gated from Idea to Maintenance
          </div>
          <h1 className="text-6xl font-bold tracking-tight text-slate-900 leading-[1.05]">
            From idea to code,
            <br />
            <span className="text-terracotta-600">guided at every step.</span>
          </h1>
          <p className="mt-6 text-xl text-slate-600 leading-relaxed">
            SOJIP turns abstract ideas into deployable software through seven
            disciplined phases, an AI Mentor at every gate, and a Workspace
            that meets beginners and independent builders where they are.
          </p>
          <div className="mt-10 flex flex-wrap gap-4">
            <Link
              href="/register"
              className="inline-flex items-center gap-2 bg-terracotta-600 text-white px-6 py-3 rounded-lg hover:bg-terracotta-700 transition font-medium"
            >
              Start your journey
              <ArrowRight className="w-4 h-4" />
            </Link>
            <Link
              href="#phases"
              className="inline-flex items-center gap-2 border border-slate-300 text-slate-700 px-6 py-3 rounded-lg hover:bg-white transition font-medium"
            >
              See how it works
            </Link>
          </div>
        </div>
      </section>

      {/* Features */}
      <section id="features" className="border-t border-slate-200 bg-white scroll-mt-16">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <p className="text-xs font-semibold tracking-widest uppercase text-terracotta-600 mb-3">
            What you actually get
          </p>
          <h2 className="text-3xl font-bold tracking-tight text-slate-900 mb-12 max-w-xl">
            Every feature exists to catch a real gap, not to look impressive.
          </h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {FEATURES.map(({ icon: Icon, title, body }) => (
              <div
                key={title}
                className="border border-slate-200 rounded-xl p-6 hover:border-terracotta-200 hover:shadow-sm transition"
              >
                <div className="w-10 h-10 rounded-lg bg-terracotta-50 flex items-center justify-center mb-4">
                  <Icon className="w-5 h-5 text-terracotta-600" />
                </div>
                <h3 className="font-semibold text-slate-900 mb-1.5">{title}</h3>
                <p className="text-sm text-slate-600 leading-relaxed">{body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* The journey / phases */}
      <section id="phases" className="border-t border-slate-200 bg-offwhite scroll-mt-16">
        <div className="max-w-6xl mx-auto px-6 py-20">
          <p className="text-xs font-semibold tracking-widest uppercase text-terracotta-600 mb-3">
            How it works
          </p>
          <h2 className="text-3xl font-bold tracking-tight text-slate-900 mb-12 max-w-xl">
            Seven phases. Each one has to actually pass before the next unlocks.
          </h2>
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {PHASE_ORDER.map((phase, i) => (
              <div key={phase} className="bg-white border border-slate-200 rounded-xl p-5">
                <div className="flex items-center gap-2 mb-2">
                  <span className="text-xs font-mono text-terracotta-500">
                    {String(i + 1).padStart(2, "0")}
                  </span>
                  <span className="font-semibold text-slate-900">
                    {PHASE_LABEL_LONG[phase]}
                  </span>
                </div>
                <p className="text-xs text-slate-500 leading-relaxed">{PHASE_BLURB[phase]}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* For teachers */}
      <section className="border-t border-slate-200 bg-white">
        <div className="max-w-6xl mx-auto px-6 py-20 grid lg:grid-cols-2 gap-12 items-center">
          <div>
            <p className="text-xs font-semibold tracking-widest uppercase text-terracotta-600 mb-3">
              For teachers
            </p>
            <h2 className="text-3xl font-bold tracking-tight text-slate-900 mb-6">
              Run a whole cohort without becoming a full-time TA.
            </h2>
            <ul className="space-y-4">
              {[
                "Publish a Teacher Note per phase — with a checklist that mirrors the real gate criteria, downloadable as a PDF for anyone who'd rather read it offline.",
                "Spot-check any student's Idea or Blueprint from the dashboard without waiting for them to reach Deployment.",
                "Use Phase Rush as a diagnostic — a quick quiz on what a phase's gate actually checks, not a graded assignment.",
                "Set a tenant-wide gate policy (flexible or strict), with per-project overrides when a cohort is ready for it.",
              ].map((item) => (
                <li key={item} className="flex gap-3 text-sm text-slate-600 leading-relaxed">
                  <ShieldCheck className="w-4 h-4 text-terracotta-500 shrink-0 mt-0.5" />
                  {item}
                </li>
              ))}
            </ul>
          </div>
          <div className="bg-offwhite border border-slate-200 rounded-2xl p-8">
            <div className="flex items-center gap-2 mb-4">
              <Gamepad2 className="w-5 h-5 text-terracotta-500" />
              <span className="font-semibold text-slate-900">Built to be used, not just read</span>
            </div>
            <p className="text-sm text-slate-600 leading-relaxed">
              Teacher Notes, the Resource Library, and Phase Rush all point at
              the same source of truth as the gates themselves — students
              aren&rsquo;t learning a separate curriculum from what actually
              gets checked.
            </p>
          </div>
        </div>
      </section>

      {/* Final CTA */}
      <section className="border-t border-slate-200 bg-terracotta-600">
        <div className="max-w-6xl mx-auto px-6 py-16 text-center">
          <h2 className="text-3xl font-bold tracking-tight text-white mb-4">
            Ready to build something that actually ships?
          </h2>
          <p className="text-terracotta-50 mb-8 max-w-xl mx-auto">
            Start at the Idea phase. The gate will tell you what&rsquo;s
            actually missing.
          </p>
          <Link
            href="/register"
            className="inline-flex items-center gap-2 bg-white text-terracotta-700 px-6 py-3 rounded-lg hover:bg-terracotta-50 transition font-medium"
          >
            Start your journey
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </section>

      <footer className="border-t border-slate-200 bg-white">
        <div className="max-w-6xl mx-auto px-6 py-8 text-sm text-slate-500 flex flex-wrap items-center justify-between gap-4">
          <span>&copy; {new Date().getFullYear()} SOJIP Platform</span>
          <nav aria-label="Footer" className="flex items-center gap-6">
            <Link href="/pricing" className="hover:text-slate-700">Pricing</Link>
            <Link href="#features" className="hover:text-slate-700">Features</Link>
            <Link href="/login" className="hover:text-slate-700">Sign in</Link>
            <Link href="/terms" className="hover:text-slate-700">Terms</Link>
            <Link href="/privacy" className="hover:text-slate-700">Privacy</Link>
            <Link href="/contact" className="hover:text-slate-700">Contact</Link>
          </nav>
          <span className="font-mono text-xs">v0.1.0-mvp</span>
        </div>
      </footer>
    </main>
  );
}
