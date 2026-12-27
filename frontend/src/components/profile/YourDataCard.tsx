"use client";

import { useSkillpathOnly } from "@/lib/use-skillpath-only";
import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Download, Loader2, Trash2 } from "lucide-react";
import { toast } from "sonner";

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
import { ApiError } from "@/lib/api-client";
import { LEGAL } from "@/lib/legal";
import { deleteMyAccount, downloadMyData } from "@/lib/privacy-api";
import { useAuthStore } from "@/store/authStore";

const errText = (e: unknown) => (e instanceof ApiError ? e.detail : "Something went wrong.");

/** "Download my data" and "Delete my account" — the person's own controls. */
export function YourDataCard() {
  const router = useRouter();
  const { user, logout } = useAuthStore();
  // Accounts at Sojip Skillpath have no password here: they confirm with their email instead.
  const skillpathOnly = useSkillpathOnly() === true;
  const [downloading, setDownloading] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [password, setPassword] = useState("");
  const [typed, setTyped] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function download() {
    setDownloading(true);
    try {
      await downloadMyData();
      toast.success("Your data has been downloaded");
    } catch (e) {
      toast.error("Couldn't download your data", { description: errText(e) });
    } finally {
      setDownloading(false);
    }
  }

  async function remove() {
    setDeleting(true);
    setError(null);
    try {
      await deleteMyAccount(skillpathOnly ? "" : password, skillpathOnly ? password : "");
      toast.success("Your account has been deleted");
      logout();
      router.push("/");
    } catch (e) {
      setError(errText(e));
      setDeleting(false);
    }
  }

  function close() {
    if (deleting) return;
    setConfirming(false);
    setPassword("");
    setTyped("");
    setError(null);
  }

  return (
    <div className="mt-8 bg-white border border-slate-200 rounded-2xl p-8">
      <h2 className="text-lg font-semibold text-slate-900">Your data</h2>
      <p className="mt-1 text-sm text-slate-500">
        You&rsquo;re in control of your information. See the{" "}
        <Link href="/privacy" className="text-terracotta-600 underline">Privacy Policy</Link> for what
        we hold and why.
      </p>

      <div className="mt-6 flex items-start justify-between gap-4 flex-wrap">
        <div className="max-w-sm">
          <div className="text-sm font-medium text-slate-900">Download my data</div>
          <p className="text-xs text-slate-500 mt-0.5">
            A file with your account details, projects, reviews and scores. Other people&rsquo;s
            names are left out.
          </p>
        </div>
        <Button variant="outline" onClick={download} disabled={downloading}>
          {downloading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Download className="w-4 h-4" />}
          Download
        </Button>
      </div>

      <div className="mt-6 pt-6 border-t border-slate-200 flex items-start justify-between gap-4 flex-wrap">
        <div className="max-w-sm">
          <div className="text-sm font-medium text-red-700">Delete my account</div>
          <p className="text-xs text-slate-500 mt-0.5">
            Permanently removes your account, your projects, your scores and the reviews you wrote.
            This can&rsquo;t be undone.
          </p>
        </div>
        <Button
          variant="destructiveOutline"
          onClick={() => setConfirming(true)}
        >
          <Trash2 className="w-4 h-4" />
          Delete&hellip;
        </Button>
      </div>

      <Dialog open={confirming} onOpenChange={(o) => !o && close()}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Delete your account?</DialogTitle>
            <DialogDescription>
              This permanently deletes <strong>{user?.email}</strong>, your projects and everything
              in them, your scores, and the peer reviews you wrote (other people will no longer see
              them). It can&rsquo;t be undone.
            </DialogDescription>
          </DialogHeader>
          <ul className="text-xs text-slate-600 list-disc pl-5 space-y-1">
            <li>
              Copies in our database backups disappear as those backups expire (up to{" "}
              {LEGAL.backupRetentionDays} days).
            </li>
            <li>If you connected GitHub, we&rsquo;ll ask GitHub to revoke SOJIP&rsquo;s access.</li>
            {user?.role === "admin" && (
              <li className="text-amber-700">
                You&rsquo;re an administrator: if you&rsquo;re the only one, make someone else an
                admin first.
              </li>
            )}
          </ul>
          <div className="space-y-3">
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">
                {skillpathOnly ? "Your email address" : "Your password"}
              </Label>
              <Input
                type={skillpathOnly ? "email" : "password"}
                autoComplete={skillpathOnly ? "off" : "current-password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
              {skillpathOnly && (
                <p className="mt-1 text-xs text-slate-500">
                  This deletes your SOJIP Studio account only. Your Sojip Skillpath account stays.
                </p>
              )}
            </div>
            <div>
              <Label className="text-xs text-slate-600 mb-1.5 block">
                Type <strong>DELETE</strong> to confirm
              </Label>
              <Input value={typed} onChange={(e) => setTyped(e.target.value)} />
            </div>
            {error && <p className="text-sm text-red-600">{error}</p>}
          </div>
          <DialogFooter>
            <Button variant="ghost" onClick={close} disabled={deleting}>Cancel</Button>
            <Button
              variant="destructive"
              onClick={remove}
              disabled={deleting || !password || typed !== "DELETE"}
            >
              {deleting && <Loader2 className="w-4 h-4 animate-spin" />}
              Delete my account
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
