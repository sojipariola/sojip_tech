"use client";

import { SKILLPATH_URL } from "@/lib/links";
import { useSkillpathOnly } from "@/lib/use-skillpath-only";
import { FormEvent, useState } from "react";
import { Loader2, Mail } from "lucide-react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/api-client";
import { requestEmailChange, updateMyName } from "@/lib/profile-api";
import { useAuthStore } from "@/store/authStore";

const errText = (e: unknown) => (e instanceof ApiError ? e.detail : "Something went wrong.");

/** Correct your name; change your sign-in email (confirmed by a link). */
export function AccountDetailsCard() {
  const { user, setUser } = useAuthStore();
  const [name, setName] = useState(user?.full_name ?? "");
  const [savingName, setSavingName] = useState(false);

  const [newEmail, setNewEmail] = useState("");
  const [password, setPassword] = useState("");
  const [sending, setSending] = useState(false);
  const [emailError, setEmailError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const skillpathOnly = useSkillpathOnly() === true;

  if (!user) return null;
  const nameChanged = name.trim().replace(/\s+/g, " ") !== user.full_name;

  async function saveName(e: FormEvent) {
    e.preventDefault();
    setSavingName(true);
    try {
      const updated = await updateMyName(name);
      setUser(updated);
      setName(updated.full_name);
      toast.success("Name updated");
    } catch (err) {
      toast.error("Couldn't update your name", { description: errText(err) });
    } finally {
      setSavingName(false);
    }
  }

  async function changeEmail(e: FormEvent) {
    e.preventDefault();
    setSending(true);
    setEmailError(null);
    try {
      await requestEmailChange(newEmail.trim(), password);
      setSentTo(newEmail.trim());
      setPassword("");
    } catch (err) {
      setEmailError(errText(err));
    } finally {
      setSending(false);
    }
  }

  return (
    <div className="mt-8 bg-white border border-slate-200 rounded-2xl p-8">
      <h2 className="text-lg font-semibold text-slate-900">Account details</h2>

      <form onSubmit={saveName} className="mt-5 flex items-end gap-3 flex-wrap">
        <div className="flex-1 min-w-[220px]">
          <label htmlFor="full_name" className="text-xs text-slate-600 mb-1.5 block">Your name</label>
          <Input id="full_name" value={name} onChange={(e) => setName(e.target.value)} maxLength={255} />
        </div>
        <Button type="submit" loading={savingName} disabled={!nameChanged || name.trim().length < 2}>
          Save name
        </Button>
      </form>

      {skillpathOnly ? (
        <div className="mt-8 pt-6 border-t border-slate-200">
          <div className="text-sm font-medium text-slate-900">Email, password and role</div>
          <p className="text-sm text-slate-500 mt-0.5">
            You sign in with <strong className="text-slate-700">{user.email}</strong> through your Sojip
            Skillpath account. Change your email or password there; your role and institution are set
            there too.
          </p>
          <Button asChild variant="outline" className="mt-3">
            <a href={`${SKILLPATH_URL}/account`}>Manage your account on Sojip Skillpath ↗</a>
          </Button>
        </div>
      ) : (
      <div className="mt-8 pt-6 border-t border-slate-200">
        <div className="text-sm font-medium text-slate-900">Email address</div>
        <p className="text-sm text-slate-500 mt-0.5">
          You sign in with <strong className="text-slate-700">{user.email}</strong>. To change it we
          send a confirmation link to the new address &mdash; nothing changes until you follow it.
        </p>

        {sentTo ? (
          <div className="mt-4 rounded-lg border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-900 flex gap-2.5">
            <Mail className="w-4 h-4 mt-0.5 shrink-0" />
            <div>
              If <strong>{sentTo}</strong> can be used, we&rsquo;ve sent it a confirmation link (it
              expires in an hour). Your email stays the same until you follow it.
              <button className="block mt-1 underline" onClick={() => { setSentTo(null); setNewEmail(""); }}>
                Use a different address
              </button>
            </div>
          </div>
        ) : (
          <form onSubmit={changeEmail} className="mt-4 grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="new_email" className="text-xs text-slate-600 mb-1.5 block">New email</label>
              <Input id="new_email" type="email" value={newEmail} onChange={(e) => setNewEmail(e.target.value)} required />
            </div>
            <div>
              <label htmlFor="pw_for_email" className="text-xs text-slate-600 mb-1.5 block">Your password</label>
              <Input id="pw_for_email" type="password" autoComplete="current-password" value={password}
                     onChange={(e) => setPassword(e.target.value)} required />
            </div>
            {emailError && <p className="sm:col-span-2 text-sm text-red-600">{emailError}</p>}
            <div className="sm:col-span-2">
              <Button type="submit" variant="outline" disabled={sending || !newEmail || !password}>
                {sending && <Loader2 className="w-4 h-4 animate-spin" />}
                Send confirmation link
              </Button>
            </div>
          </form>
        )}
      </div>
      )}
    </div>
  );
}
