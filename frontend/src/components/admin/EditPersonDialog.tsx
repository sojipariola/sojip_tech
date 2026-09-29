"use client";

import { FormEvent, useState } from "react";
import { Loader2 } from "lucide-react";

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
import { type AdminUser, updateAdminUser } from "@/lib/admin-users-api";

/** Fix a misspelt name or a mistyped email for someone in your institution. */
export function EditPersonDialog({
  person,
  onClose,
  onSaved,
}: {
  person: AdminUser;
  onClose: () => void;
  onSaved: (updated: AdminUser) => void;
}) {
  const [name, setName] = useState(person.full_name);
  const [email, setEmail] = useState(person.email);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const changed = name.trim() !== person.full_name || email.trim() !== person.email;
  const emailChanged = email.trim() !== person.email;

  async function save(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const body: { full_name?: string; email?: string } = {};
      if (name.trim() !== person.full_name) body.full_name = name.trim();
      if (emailChanged) body.email = email.trim();
      onSaved(await updateAdminUser(person.id, body));
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && !busy && onClose()}>
      <DialogContent>
        <form onSubmit={save} className="space-y-4">
          <DialogHeader>
            <DialogTitle>Edit {person.full_name}</DialogTitle>
            <DialogDescription>Correct a misspelt name or a mistyped email address.</DialogDescription>
          </DialogHeader>
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">Name</Label>
            <Input value={name} onChange={(e) => setName(e.target.value)} maxLength={255} />
          </div>
          <div>
            <Label className="text-xs text-slate-600 mb-1.5 block">Email</Label>
            <Input type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            {emailChanged && (
              <p className="text-xs text-amber-700 mt-1.5">
                They&rsquo;ll sign in with the new address from now on. Password-reset links already
                sent to the old address stop working. Nothing is emailed to them automatically.
              </p>
            )}
          </div>
          {error && <p className="text-sm text-red-600">{error}</p>}
          <DialogFooter>
            <Button type="button" variant="ghost" onClick={onClose} disabled={busy}>Cancel</Button>
            <Button type="submit" disabled={busy || !changed || name.trim().length < 2 || !email.trim()}>
              {busy && <Loader2 className="w-4 h-4 animate-spin" />}
              Save
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
