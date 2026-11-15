"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { Building2, Database, Loader2, Plus, ScrollText, Shield, Users } from "lucide-react";
import clsx from "clsx";
import { toast } from "sonner";

import { HeaderBrand } from "@/components/shared/HeaderBrand";
import { DeleteConfirmDialog } from "@/components/admin/DeleteConfirmDialog";
import { ResetLinkDialog } from "@/components/admin/ResetLinkDialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { ApiError } from "@/lib/api-client";
import { Plan, listPublicPlans } from "@/lib/billing-api";
import {
  PlatformUser,
  ResetLink,
  TenantOverview,
  changeTenantPlan,
  createTenant,
  issueTenantUserResetLink,
  listTenantUsers,
  listTenants,
  reactivateTenant,
  suspendTenant,
  updateTenant,
} from "@/lib/platform-api";
import { deleteInstitution } from "@/lib/privacy-api";
import { useAuthStore } from "@/store/authStore";

const SLUG_RE = /^[a-z0-9](?:[a-z0-9-]{0,48}[a-z0-9])$/;

const slugify = (name: string) =>
  name
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 50);

const planLabel = (p: Plan) =>
  p.plan_group === "free" ? p.name : `${p.name} · ${p.billing_interval}`;

const fmtDate = (iso: string | null) =>
  iso ? new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" }) : "—";

const errText = (e: unknown) => (e instanceof ApiError ? e.detail : "Unknown error");

export default function PlatformPage() {
  const { user } = useAuthStore();
  const [tenants, setTenants] = useState<TenantOverview[]>([]);
  const [plans, setPlans] = useState<Plan[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);

  const [creating, setCreating] = useState(false);
  const [planTarget, setPlanTarget] = useState<TenantOverview | null>(null);
  const [usersTarget, setUsersTarget] = useState<TenantOverview | null>(null);
  const [closing, setClosing] = useState<TenantOverview | null>(null);

  const load = useCallback(async () => {
    setError(null);
    try {
      const [t, p] = await Promise.all([listTenants(), listPublicPlans()]);
      setTenants(t);
      setPlans(p);
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (user?.is_platform_admin) load();
    else setLoading(false);
  }, [user, load]);

  const totals = useMemo(
    () => ({
      institutions: tenants.length,
      active: tenants.filter((t) => t.is_active).length,
      users: tenants.reduce((n, t) => n + t.user_count, 0),
      projects: tenants.reduce((n, t) => n + t.project_count, 0),
    }),
    [tenants]
  );

  function replace(updated: TenantOverview) {
    setTenants((prev) => prev.map((t) => (t.id === updated.id ? updated : t)));
  }

  async function run(id: string, fn: () => Promise<TenantOverview>, ok: string) {
    setBusy(id);
    try {
      replace(await fn());
      toast.success(ok);
    } catch (e) {
      toast.error("That didn't work", { description: errText(e) });
    } finally {
      setBusy(null);
    }
  }

  function toggleActive(t: TenantOverview) {
    if (t.is_active) {
      const ok = window.confirm(
        `Suspend ${t.name}?\n\nEveryone in this institution is signed out on their next request ` +
          `and can't sign back in until you reactivate it. Nothing is deleted.\n\n` +
          `What they will see: a clear message that their institution's access is suspended. ` +
          `Students and teachers are told to contact their administrator; administrators are told ` +
          `to contact SOJIP support. They can't sign up either.`
      );
      if (!ok) return;
      run(t.id, () => suspendTenant(t.id), `${t.name} suspended`);
    } else {
      run(t.id, () => reactivateTenant(t.id), `${t.name} reactivated`);
    }
  }

  if (!user?.is_platform_admin) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-offwhite">
        <div className="text-center max-w-md">
          <Shield className="w-8 h-8 text-slate-300 mx-auto mb-3" />
          <p className="text-slate-600">Only platform administrators can open this page.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-6xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <span className="text-sm text-slate-500">Platform</span>
        </div>
      </header>

      <main className="max-w-6xl mx-auto px-6 py-12">
        <div className="flex items-start justify-between gap-4 mb-8 flex-wrap">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
              <Building2 className="w-7 h-7 text-terracotta-500" />
              Institutions
            </h1>
            <p className="mt-2 text-slate-500 max-w-2xl">
              Who is on SOJIP, what they pay for, and how big they are. This
              console shows account metadata only &mdash; a student&rsquo;s
              projects and notes are never shown here.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {process.env.NEXT_PUBLIC_PGADMIN_URL && (
              <Button variant="outline" asChild>
                <a
                  href={process.env.NEXT_PUBLIC_PGADMIN_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  <Database className="w-4 h-4" />
                  Database
                </a>
              </Button>
            )}
            <Button variant="outline" asChild>
              <Link href="/platform/audit">
                <ScrollText className="w-4 h-4" />
                Activity log
              </Link>
            </Button>
            <Button onClick={() => setCreating(true)}>
              <Plus className="w-4 h-4" />
              New institution
            </Button>
          </div>
        </div>

        <div className="grid grid-cols-3 gap-3 mb-8">
          {[
            ["Institutions", `${totals.active} / ${totals.institutions}`, "active"],
            ["People", totals.users, "accounts"],
            ["Projects", totals.projects, "across all"],
          ].map(([label, value, hint]) => (
            <div key={String(label)} className="bg-white border border-slate-200 rounded-xl px-4 py-3">
              <div className="text-xs uppercase tracking-wide text-slate-400">{label}</div>
              <div className="text-2xl font-bold text-slate-900">{value}</div>
              <div className="text-xs text-slate-400">{hint}</div>
            </div>
          ))}
        </div>

        {loading && (
          <div className="flex items-center gap-2 text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin" /> Loading&hellip;
          </div>
        )}
        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700 mb-4">
            {error}
          </div>
        )}

        <div className="space-y-3">
          {tenants.map((t) => (
            <div
              key={t.id}
              className={clsx(
                "bg-white border rounded-xl p-5",
                t.is_active ? "border-slate-200" : "border-red-200 bg-red-50/30"
              )}
            >
              <div className="flex items-start justify-between gap-4 flex-wrap">
                <div className="min-w-0">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h2 className="font-semibold text-slate-900">{t.name}</h2>
                    <code className="text-xs text-slate-400">{t.slug}</code>
                    <span
                      className={clsx(
                        "text-[10px] uppercase tracking-wide font-semibold px-2 py-0.5 rounded",
                        t.is_active
                          ? "bg-emerald-50 text-emerald-700 border border-emerald-200"
                          : "bg-red-100 text-red-700 border border-red-200"
                      )}
                    >
                      {t.is_active ? "Active" : "Suspended"}
                    </span>
                  </div>
                  <div className="mt-1 text-xs text-slate-500">
                    {t.admin_emails.length ? `Admin: ${t.admin_emails.join(", ")}` : "No active admin"}
                  </div>
                </div>

                <div className="flex items-center gap-2 flex-wrap">
                  <Select
                    value={t.registration_mode}
                    onValueChange={(v) =>
                      run(t.id, () => updateTenant(t.id, { registration_mode: v as "open" | "invite_only" }),
                        "Sign-up policy updated")
                    }
                    disabled={busy === t.id}
                  >
                    <SelectTrigger className="h-8 w-[140px] text-xs">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="open">Open sign-up</SelectItem>
                      <SelectItem value="invite_only">Invite only</SelectItem>
                    </SelectContent>
                  </Select>
                  <Button size="sm" variant="outline" onClick={() => setPlanTarget(t)} disabled={busy === t.id}>
                    Change plan
                  </Button>
                  <Button size="sm" variant="outline" onClick={() => setUsersTarget(t)}>
                    <Users className="w-3.5 h-3.5" />
                    People
                  </Button>
                  <Button
                    size="sm"
                    variant={t.is_active ? "outline" : "default"}
                    onClick={() => toggleActive(t)}
                    disabled={busy === t.id}
                  >
                    {busy === t.id ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : null}
                    {t.is_active ? "Suspend" : "Reactivate"}
                  </Button>
                  {!t.is_active && (
                    <Button
                      size="sm"
                      variant="destructiveOutline"
                      onClick={() => setClosing(t)}
                    >
                      Delete&hellip;
                    </Button>
                  )}
                </div>
              </div>

              <dl className="mt-4 grid grid-cols-2 md:grid-cols-5 gap-4 text-sm">
                <div>
                  <dt className="text-xs text-slate-400">Plan</dt>
                  <dd className="text-slate-800">
                    {t.plan_name ?? "None"}
                    {t.plan_interval && <span className="text-slate-400"> · {t.plan_interval}</span>}
                  </dd>
                  {t.subscription_status && (
                    <dd className="text-xs text-slate-400 capitalize">{t.subscription_status}</dd>
                  )}
                </div>
                <div>
                  <dt className="text-xs text-slate-400">People</dt>
                  <dd className="text-slate-800">{t.user_count}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-400">Projects</dt>
                  <dd className="text-slate-800">{t.project_count}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-400">Registered</dt>
                  <dd className="text-slate-800">{fmtDate(t.registered_at)}</dd>
                </div>
                <div>
                  <dt className="text-xs text-slate-400">Plan renews</dt>
                  <dd className="text-slate-800">{fmtDate(t.current_period_end)}</dd>
                </div>
              </dl>
            </div>
          ))}
        </div>
      </main>

      {creating && (
        <NewInstitutionDialog
          plans={plans}
          onClose={() => setCreating(false)}
          onCreated={(t) => {
            setTenants((prev) => [...prev, t]);
            setCreating(false);
            toast.success(`${t.name} created`, {
              description: `Its admin can now sign in with institution "${t.slug}".`,
            });
          }}
        />
      )}
      {planTarget && (
        <ChangePlanDialog
          tenant={planTarget}
          plans={plans}
          onClose={() => setPlanTarget(null)}
          onChanged={(t) => {
            replace(t);
            setPlanTarget(null);
            toast.success(`${t.name} is now on ${t.plan_name}`);
          }}
        />
      )}
      {closing && (
        <DeleteConfirmDialog
          title={`Permanently delete ${closing.name}?`}
          description={
            <>
              This erases the institution and <strong>everything it owns</strong>:{" "}
              {closing.user_count} {closing.user_count === 1 ? "person" : "people"} and{" "}
              {closing.project_count} {closing.project_count === 1 ? "project" : "projects"},
              with their reviews, scores and subscription history. It can&rsquo;t be undone.
            </>
          }
          consequences={
            <>
              Only a suspended institution can be deleted. A record that it happened (name, code,
              how many people) is kept in the activity log; no personal data is.
            </>
          }
          confirmLabel={`Type the sign-in code ${closing.slug} to confirm`}
          confirmValue={closing.slug}
          actionLabel="Delete institution"
          onClose={() => setClosing(null)}
          onConfirm={async () => {
            await deleteInstitution(closing.id, closing.slug);
            setTenants((prev) => prev.filter((x) => x.id !== closing.id));
            toast.success(`${closing.name} was deleted`);
            setClosing(null);
          }}
        />
      )}
      {usersTarget && <PeopleDialog tenant={usersTarget} onClose={() => setUsersTarget(null)} />}
    </div>
  );
}

function NewInstitutionDialog({
  plans,
  onClose,
  onCreated,
}: {
  plans: Plan[];
  onClose: () => void;
  onCreated: (t: TenantOverview) => void;
}) {
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [slugEdited, setSlugEdited] = useState(false);
  const [adminName, setAdminName] = useState("");
  const [adminEmail, setAdminEmail] = useState("");
  const [adminPassword, setAdminPassword] = useState("");
  const [planSlug, setPlanSlug] = useState("free");
  const [mode, setMode] = useState<"open" | "invite_only">("invite_only");
  const [saving, setSaving] = useState(false);

  const slugOk = SLUG_RE.test(slug);
  const ready =
    name.trim().length >= 2 && slugOk && adminName.trim().length >= 2 &&
    adminEmail.includes("@") && adminPassword.length >= 8;

  async function submit() {
    setSaving(true);
    try {
      onCreated(
        await createTenant({
          name: name.trim(), slug, admin_email: adminEmail.trim(),
          admin_full_name: adminName.trim(), admin_password: adminPassword,
          plan_slug: planSlug, registration_mode: mode,
        })
      );
    } catch (e) {
      toast.error("Couldn't create the institution", { description: errText(e) });
      setSaving(false);
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent className="max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>New institution</DialogTitle>
          <DialogDescription>
            Creates an isolated space with its own first administrator. That
            person signs in with the code below and creates everyone else.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-3 py-1">
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">Institution name</Label>
            <Input
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                if (!slugEdited) setSlug(slugify(e.target.value));
              }}
              placeholder="e.g. Group of Professional Forex Traders"
              autoFocus
            />
          </div>
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">
              Sign-in code (lowercase letters, numbers, hyphens)
            </Label>
            <Input
              value={slug}
              onChange={(e) => {
                setSlugEdited(true);
                setSlug(e.target.value.toLowerCase());
              }}
              className={clsx(slug && !slugOk && "border-red-300")}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">Admin&rsquo;s full name</Label>
              <Input value={adminName} onChange={(e) => setAdminName(e.target.value)} />
            </div>
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">Admin&rsquo;s email</Label>
              <Input type="email" value={adminEmail} onChange={(e) => setAdminEmail(e.target.value)} />
            </div>
          </div>
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">
              Temporary password (min 8) &mdash; share it with them yourself
            </Label>
            <Input type="text" value={adminPassword} onChange={(e) => setAdminPassword(e.target.value)} />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">Plan</Label>
              <Select value={planSlug} onValueChange={setPlanSlug}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {plans.map((p) => (
                    <SelectItem key={p.slug} value={p.slug}>{planLabel(p)}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">How people join</Label>
              <Select value={mode} onValueChange={(v) => setMode(v as "open" | "invite_only")}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  <SelectItem value="invite_only">Invite only (admin creates accounts)</SelectItem>
                  <SelectItem value="open">Open sign-up</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={onClose} disabled={saving}>Cancel</Button>
          <Button onClick={submit} disabled={!ready || saving}>
            {saving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
            Create institution
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function ChangePlanDialog({
  tenant, plans, onClose, onChanged,
}: {
  tenant: TenantOverview;
  plans: Plan[];
  onClose: () => void;
  onChanged: (t: TenantOverview) => void;
}) {
  const [planSlug, setPlanSlug] = useState(tenant.plan_slug ?? "free");
  const [note, setNote] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit() {
    setSaving(true);
    try {
      onChanged(await changeTenantPlan(tenant.id, planSlug, note.trim() || undefined));
    } catch (e) {
      toast.error("Couldn't change the plan", { description: errText(e) });
      setSaving(false);
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Change plan for {tenant.name}</DialogTitle>
          <DialogDescription>
            The previous subscription is kept in the history as canceled.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-3 py-1">
          <Select value={planSlug} onValueChange={setPlanSlug}>
            <SelectTrigger><SelectValue /></SelectTrigger>
            <SelectContent>
              {plans.map((p) => (
                <SelectItem key={p.slug} value={p.slug}>
                  {planLabel(p)} — {p.price_cents === 0 ? "free" : `$${(p.price_cents / 100).toFixed(0)}`}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
          <Input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Note (optional), e.g. invoice #, reason" />
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={onClose} disabled={saving}>Cancel</Button>
          <Button onClick={submit} disabled={saving || planSlug === tenant.plan_slug}>
            {saving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
            Change plan
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function PeopleDialog({ tenant, onClose }: { tenant: TenantOverview; onClose: () => void }) {
  const [people, setPeople] = useState<PlatformUser[] | null>(null);
  const [link, setLink] = useState<{ person: PlatformUser; data: ResetLink } | null>(null);

  useEffect(() => {
    listTenantUsers(tenant.id)
      .then(setPeople)
      .catch((e) => toast.error("Couldn't load people", { description: errText(e) }));
  }, [tenant.id]);

  async function reset(p: PlatformUser) {
    try {
      setLink({ person: p, data: await issueTenantUserResetLink(tenant.id, p.id) });
    } catch (e) {
      toast.error("Couldn't create a reset link", { description: errText(e) });
    }
  }

  return (
    <>
      <Dialog open onOpenChange={(o) => !o && onClose()}>
        <DialogContent className="max-w-2xl max-h-[85vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>People in {tenant.name}</DialogTitle>
            <DialogDescription>
              For support only &mdash; accounts and roles, never their work. To
              recover a locked-out admin, create a reset link and give it to them.
            </DialogDescription>
          </DialogHeader>
          {!people ? (
            <Loader2 className="w-4 h-4 animate-spin text-slate-400" />
          ) : (
            <ul className="divide-y divide-slate-100">
              {people.map((p) => (
                <li key={p.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="text-sm font-medium text-slate-900 truncate">
                      {p.full_name}
                      {p.is_platform_admin && (
                        <span className="ml-2 text-[10px] uppercase text-terracotta-700 bg-terracotta-50 border border-terracotta-200 px-1.5 py-0.5 rounded">
                          platform admin
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-slate-500 truncate">
                      {p.email} · {p.role}{!p.is_active && " · deactivated"}
                    </div>
                  </div>
                  <Button size="sm" variant="outline" onClick={() => reset(p)}>
                    Reset link
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </DialogContent>
      </Dialog>
      {link && (
        <ResetLinkDialog
          personName={link.person.full_name}
          link={link.data.reset_link}
          expiresInMinutes={link.data.expires_in_minutes}
          onClose={() => setLink(null)}
        />
      )}
    </>
  );
}
