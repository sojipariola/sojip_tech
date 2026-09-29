"use client";

import { useState } from "react";
import { Check, Copy } from "lucide-react";

import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

/**
 * Shows a one-time password-reset link for the admin to hand over.
 *
 * There is no email provider wired in yet, so nothing is sent — the admin
 * passes the link to the person themselves. That's why the wording is
 * blunt about who should receive it.
 */
export function ResetLinkDialog({
  personName,
  link,
  expiresInMinutes,
  onClose,
}: {
  personName: string;
  link: string;
  expiresInMinutes: number;
  onClose: () => void;
}) {
  const [copied, setCopied] = useState(false);

  async function copy() {
    try {
      await navigator.clipboard.writeText(link);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Clipboard blocked (e.g. insecure context): the field is selectable.
    }
  }

  return (
    <Dialog open onOpenChange={(open) => !open && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Password reset link for {personName}</DialogTitle>
          <DialogDescription>
            Nothing has been emailed. Give this link to {personName} yourself
            &mdash; it works once and expires in {expiresInMinutes} minutes.
            Anyone who has it can set that account&rsquo;s password, so share it
            only with them.
          </DialogDescription>
        </DialogHeader>
        <div className="flex items-center gap-2">
          <Input
            readOnly
            size="sm"
            aria-label="Password reset link"
            value={link}
            onFocus={(e) => e.currentTarget.select()}
            className="flex-1 min-w-0 bg-slate-50 font-mono text-xs text-slate-700"
          />
          <Button size="sm" variant="outline" onClick={copy}>
            {copied ? <Check className="w-3.5 h-3.5" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? "Copied" : "Copy"}
          </Button>
        </div>
        <DialogFooter>
          <Button onClick={onClose}>Done</Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
