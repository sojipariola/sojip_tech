"use client";

import { SKILLPATH_URL } from "@/lib/links";
import { useSkillpathOnly } from "@/lib/use-skillpath-only";
import { useCallback, useEffect, useState } from "react";
import { Loader2, Plus, Shield, UserCog } from "lucide-react";
import clsx from "clsx";
import { toast } from "sonner";

import { AuditLog } from "@/components/admin/AuditLog";
import { DeleteConfirmDialog } from "@/components/admin/DeleteConfirmDialog";
import { EditPersonDialog } from "@/components/admin/EditPersonDialog";
import { HeaderBrand } from "@/components/shared/HeaderBrand";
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
import {
  AdminUser,
  ROLES,
  SKILL_TIERS,
  TenantSettings,
  createAdminUser,
  getTenantSettings,
  issueResetLink,
  listAdminUsers,
  updateAdminUser,
  updateTenantSettings,
} from "@/lib/admin-users-api";
import { fetchInstitutionAudit } from "@/lib/audit-api";
import { deletePerson } from "@/lib/privacy-api";
import { useAuthStore } from "@/store/authStore";

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
const errText = (e: unknown) => (e instanceof ApiError ? e.detail : "Unknown error");

const ROLE_HELP: Record<string, string> = {
  student: "Sees only their own projects.",
  innovator: "Sees only their own projects (independent builder).",
  teacher: "Sees every project and student here; can push projects and write notes.",
  admin: "Everything a teacher can, plus managing people and the plan.",
};

export default function AdminUsersPage() {
  const { user } = useAuthStore();
  const [users, setUsers] = useState<AdminUser[]>([]);
  const [settings, setSettings] = useState<TenantSettings | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [adding, setAdding] = useState(false);
  const [erasing, setErasing] = useState<AdminUser | null>(null);
  const [editing, setEditing] = useState<AdminUser | null>(null);
  const [link, setLink] = useState<{ person: AdminUser; url: string; mins: number } | null>(null);

  const isAdmin = user?.role === "admin";
  // With Sojip Skillpath sign-in, accounts, roles and institutions are managed there.
  const skillpathOnly = useSkillpathOnly() === true;

  // Recent activity: reload it after anything this page changes.
  const [auditTick, setAuditTick] = useState(0);
  const bumpAudit = () => setAuditTick((n) => n + 1);
  const loadAudit = useCallback(
    (before?: string) => fetchInstitutionAudit({ before, limit: 20 }),
    []
  );

  const load = useCallback(async () => {
    setError(null);
    try {
      const [u, s] = await Promise.all([listAdminUsers(), getTenantSettings()]);
      setUsers(u);
      setSettings(s);
    } catch (e) {
      setError(errText(e));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (isAdmin) load();
    else setLoading(false);
  }, [isAdmin, load]);

  async function patch(u: AdminUser, body: Parameters<typeof updateAdminUser>[1], ok: string) {
    setBusy(u.id);
    try {
      const updated = await updateAdminUser(u.id, body);
      setUsers((prev) => prev.map((x) => (x.id === u.id ? updated : x)));
      toast.success(ok);
      bumpAudit();
    } catch (e) {
      toast.error("That didn't work", { description: errText(e) });
    } finally {
      setBusy(null);
    }
  }

  async function setMode(mode: "open" | "invite_only") {
    try {
      setSettings(await updateTenantSettings({ registration_mode: mode }));
      toast.success(mode === "open" ? "Open sign-up on" : "Invite-only on");
      bumpAudit();
    } catch (e) {
      toast.error("Couldn't change that", { description: errText(e) });
    }
  }

  async function reset(u: AdminUser) {
    try {
      const r = await issueResetLink(u.id);
      setLink({ person: u, url: r.reset_link, mins: r.expires_in_minutes });
      bumpAudit();
    } catch (e) {
      toast.error("Couldn't create a reset link", { description: errText(e) });
    }
  }

  if (!isAdmin) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-offwhite">
        <div className="text-center max-w-md">
          <Shield className="w-8 h-8 text-slate-300 mx-auto mb-3" />
          <p className="text-slate-600">Only an institution administrator can manage people.</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-offwhite">
      <header className="border-b border-slate-200 bg-white">
        <div className="max-w-4xl mx-auto px-6 py-4 flex items-center justify-between">
          <HeaderBrand />
          <span className="text-sm text-slate-500">People</span>
        </div>
      </header>

      <main className="max-w-4xl mx-auto px-6 py-12">
        <div className="flex items-start justify-between gap-4 mb-8 flex-wrap">
          <div>
            <h1 className="text-3xl font-bold tracking-tight text-slate-900 flex items-center gap-2">
              <UserCog className="w-7 h-7 text-terracotta-500" />
              People
            </h1>
            {skillpathOnly ? (
              <p className="mt-2 text-slate-500 max-w-xl">
                Everyone signs in with their Sojip Skillpath account. New people, roles and
                institutions are set in Skillpath (Admin &rarr; Users) and apply at each
                person&rsquo;s next sign-in. Here you can set skill tiers and switch people off.
              </p>
            ) : (
              <p className="mt-2 text-slate-500 max-w-xl">
                Create accounts, set roles, and switch people off. Teachers and
                admins can only be created here &mdash; they can&rsquo;t sign
                themselves up.
              </p>
            )}
          </div>
          {skillpathOnly ? (
            <Button asChild variant="outline">
              <a href={`${SKILLPATH_URL}/admin?tab=users`}>Manage people in Skillpath ↗</a>
            </Button>
          ) : (
            <Button onClick={() => setAdding(true)}>
              <Plus className="w-4 h-4" />
              Add person
            </Button>
          )}
        </div>

        {settings && (
          <div className="bg-white border border-slate-200 rounded-xl p-5 mb-6 flex items-center justify-between gap-4 flex-wrap">
            <div className="max-w-md">
              <div className="text-sm font-semibold text-slate-900">How people join {settings.name}</div>
              <p className="text-xs text-slate-500 mt-0.5">
                {settings.registration_mode === "open"
                  ? "Anyone can sign up as a student or innovator. Choose invite-only if strangers shouldn't be able to see classmates' ideas in the review queue."
                  : "Only you can create accounts. Nobody can sign themselves up."}
              </p>
            </div>
            <Select value={settings.registration_mode} onValueChange={(v) => setMode(v as "open" | "invite_only")}>
              <SelectTrigger className="w-[180px]"><SelectValue /></SelectTrigger>
              <SelectContent>
                <SelectItem value="invite_only">Invite only</SelectItem>
                <SelectItem value="open">Open sign-up</SelectItem>
              </SelectContent>
            </Select>
          </div>
        )}

        {loading && (
          <div className="flex items-center gap-2 text-slate-500">
            <Loader2 className="w-4 h-4 animate-spin" /> Loading&hellip;
          </div>
        )}
        {error && (
          <div className="rounded-lg bg-red-50 border border-red-200 px-4 py-3 text-sm text-red-700 mb-4">{error}</div>
        )}

        <div className="space-y-2">
          {users.map((u) => {
            const isMe = u.id === user?.id;
            return (
              <div
                key={u.id}
                className={clsx(
                  "bg-white border rounded-xl px-5 py-4 flex items-center justify-between gap-4 flex-wrap",
                  u.is_active ? "border-slate-200" : "border-slate-200 opacity-60"
                )}
              >
                <div className="min-w-0">
                  <div className="font-medium text-slate-900 truncate">
                    {u.full_name}
                    {isMe && <span className="ml-2 text-xs text-slate-400">(you)</span>}
                    {!u.is_active && <span className="ml-2 text-xs text-red-600">deactivated</span>}
                  </div>
                  <div className="text-xs text-slate-500 truncate">{u.email}</div>
                </div>
                <div className="flex items-center gap-2 flex-wrap">
                  <Select
                    value={u.role}
                    onValueChange={(v) => patch(u, { role: v }, `${u.full_name} is now ${v}`)}
                    disabled={skillpathOnly || isMe || busy === u.id}
                  >
                    <SelectTrigger className="h-8 w-[120px] text-xs" title={skillpathOnly ? "Set in Sojip Skillpath" : isMe ? "You can't change your own role" : ROLE_HELP[u.role]}>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {ROLES.map((r) => (
                        <SelectItem key={r} value={r}>{cap(r)}</SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  {!skillpathOnly && (
                    <Button size="sm" variant="outline" onClick={() => reset(u)} disabled={busy === u.id}>
                      Reset link
                    </Button>
                  )}
                  {!isMe && (
                    <Button
                      size="sm"
                      variant="outline"
                      disabled={busy === u.id}
                      onClick={() =>
                        patch(u, { is_active: !u.is_active },
                          u.is_active ? `${u.full_name} deactivated` : `${u.full_name} reactivated`)
                      }
                    >
                      {u.is_active ? "Deactivate" : "Reactivate"}
                    </Button>
                  )}
                  {!isMe && (
                    <Button size="sm" variant="outline" disabled={busy === u.id} onClick={() => setEditing(u)}>
                      Edit&hellip;
                    </Button>
                  )}
                  {!isMe && (
                    <Button
                      size="sm"
                      variant="destructiveOutline"
                      disabled={busy === u.id}
                      onClick={() => setErasing(u)}
                    >
                      Delete&hellip;
                    </Button>
                  )}
                </div>
              </div>
            );
          })}
        </div>

        <section className="mt-12">
          <h2 className="text-lg font-semibold text-slate-900">Recent activity</h2>
          <p className="text-sm text-slate-500 mt-1 mb-3">
            Changes to accounts and settings here &mdash; including anything
            SOJIP staff have done for you. Passwords and reset links are never recorded.
          </p>
          <div className="bg-white border border-slate-200 rounded-xl px-5 py-2">
            <AuditLog load={loadAudit} pageSize={20} resetKey={String(auditTick)} />
          </div>
        </section>
      </main>

      {adding && (
        <AddPersonDialog
          onClose={() => setAdding(false)}
          onCreated={(u) => {
            setUsers((prev) => [...prev, u]);
            setAdding(false);
            bumpAudit();
            toast.success(`${u.full_name} added`, {
              description: "Share their temporary password with them yourself.",
            });
          }}
        />
      )}
      {editing && (
        <EditPersonDialog
          person={editing}
          onClose={() => setEditing(null)}
          onSaved={(updated) => {
            setUsers((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
            toast.success("Details updated");
            bumpAudit();
            setEditing(null);
          }}
        />
      )}
      {erasing && (
        <DeleteConfirmDialog
          title={`Permanently delete ${erasing.full_name}?`}
          description={
            <>
              This erases <strong>{erasing.email}</strong>: their account, their projects and
              everything in them, their scores, and the peer reviews they wrote. It can&rsquo;t be
              undone. If they may want a copy of their work, ask them to download it first.
            </>
          }
          consequences={
            <>
              Deactivating instead keeps their work but blocks sign-in &mdash; reversible. Backups
              hold copies for up to 14 days.
            </>
          }
          confirmLabel={`Type ${erasing.email} to confirm`}
          confirmValue={erasing.email}
          ignoreCase
          actionLabel="Delete permanently"
          onClose={() => setErasing(null)}
          onConfirm={async () => {
            await deletePerson(erasing.id, erasing.email);
            setUsers((prev) => prev.filter((x) => x.id !== erasing.id));
            toast.success(`${erasing.full_name} was deleted`);
            bumpAudit();
            setErasing(null);
          }}
        />
      )}
      {link && (
        <ResetLinkDialog
          personName={link.person.full_name}
          link={link.url}
          expiresInMinutes={link.mins}
          onClose={() => setLink(null)}
        />
      )}
    </div>
  );
}

function AddPersonDialog({
  onClose,
  onCreated,
}: {
  onClose: () => void;
  onCreated: (u: AdminUser) => void;
}) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState<string>("student");
  const [tier, setTier] = useState<string>("beginner");
  const [password, setPassword] = useState("");
  const [saving, setSaving] = useState(false);

  const ready = name.trim().length >= 2 && email.includes("@") && password.length >= 8;

  async function submit() {
    setSaving(true);
    try {
      onCreated(
        await createAdminUser({
          email: email.trim(), full_name: name.trim(), role, skill_tier: tier, password,
        })
      );
    } catch (e) {
      toast.error("Couldn't add that person", { description: errText(e) });
      setSaving(false);
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Add a person</DialogTitle>
          <DialogDescription>
            No email is sent. Give them the temporary password yourself; they
            can change it with &ldquo;Forgot password&rdquo;.
          </DialogDescription>
        </DialogHeader>
        <div className="space-y-3 py-1">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">Full name</Label>
              <Input value={name} onChange={(e) => setName(e.target.value)} autoFocus />
            </div>
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">Email</Label>
              <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">Role</Label>
              <Select value={role} onValueChange={setRole}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {ROLES.map((r) => (
                    <SelectItem key={r} value={r}>{cap(r)}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">Skill tier</Label>
              <Select value={tier} onValueChange={setTier}>
                <SelectTrigger><SelectValue /></SelectTrigger>
                <SelectContent>
                  {SKILL_TIERS.map((t) => (
                    <SelectItem key={t} value={t}>{cap(t)}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
          <p className="text-xs text-slate-500">{ROLE_HELP[role]}</p>
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">Temporary password (min 8)</Label>
            <Input type="text" value={password} onChange={(e) => setPassword(e.target.value)} />
          </div>
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={onClose} disabled={saving}>Cancel</Button>
          <Button onClick={submit} disabled={!ready || saving}>
            {saving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
            Add person
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
