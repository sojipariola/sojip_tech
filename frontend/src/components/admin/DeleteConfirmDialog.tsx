"use client";

import { useState, type ReactNode } from "react";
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

/**
 * A "type it to confirm" dialog for irreversible deletions. The action button
 * stays disabled until `confirmValue` has been typed exactly (case-insensitive
 * when `ignoreCase`), so a mis-click can't destroy anything.
 */
export function DeleteConfirmDialog({
  title,
  description,
  consequences,
  confirmLabel,
  confirmValue,
  ignoreCase = false,
  actionLabel,
  onConfirm,
  onClose,
}: {
  title: string;
  description: ReactNode;
  consequences?: ReactNode;
  confirmLabel: string;
  confirmValue: string;
  ignoreCase?: boolean;
  actionLabel: string;
  onConfirm: () => Promise<void>;
  onClose: () => void;
}) {
  const [typed, setTyped] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const matches = ignoreCase
    ? typed.trim().toLowerCase() === confirmValue.toLowerCase()
    : typed.trim() === confirmValue;

  async function run() {
    setBusy(true);
    setError(null);
    try {
      await onConfirm();
    } catch (e) {
      setError(e instanceof ApiError ? e.detail : "Something went wrong.");
      setBusy(false);
    }
  }

  return (
    <Dialog open onOpenChange={(o) => !o && !busy && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          <DialogDescription>{description}</DialogDescription>
        </DialogHeader>
        {consequences && <div className="text-xs text-slate-600">{consequences}</div>}
        <div>
          <Label className="text-xs text-slate-600 mb-1.5 block">{confirmLabel}</Label>
          <Input value={typed} onChange={(e) => setTyped(e.target.value)} autoFocus />
          {error && <p className="text-sm text-red-600 mt-2">{error}</p>}
        </div>
        <DialogFooter>
          <Button variant="ghost" onClick={onClose} disabled={busy}>Cancel</Button>
          <Button
            variant="destructive"
            onClick={run}
            disabled={!matches || busy}
          >
            {busy && <Loader2 className="w-4 h-4 animate-spin" />}
            {actionLabel}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
