"use client";

import { useCallback, useEffect, useState } from "react";
import { Loader2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api-client";
import type { AuditEvent } from "@/lib/audit-api";

type Change = { from: unknown; to: unknown };

const pretty = (v: unknown) =>
  v === "invite_only" ? "invite only" : v === true ? "active" : v === false ? "deactivated" : String(v);

function changes(e: AuditEvent): Record<string, Change> {
  const c = (e.detail as { changes?: Record<string, Change> }).changes;
  return c ?? {};
}

/** One plain sentence per event. Unknown actions fall back to their code. */
export function describe(e: AuditEvent): string {
  const label = e.target_label || "—";
  const d = e.detail as Record<string, unknown>;
  const list = (labels: Record<string, string>) =>
    Object.entries(changes(e))
      .map(([k, v]) => `${labels[k] ?? k}: ${pretty(v.from)} → ${pretty(v.to)}`)
      .join("; ");

  switch (e.action) {
    case "tenant.created":
      return `Created institution ${label} (${d.plan} plan, ${pretty(d.registration_mode)})`;
    case "tenant.updated":
      return `Updated ${label} — ${list({ name: "name", registration_mode: "sign-up" })}`;
    case "tenant.suspended":
      return `Suspended ${label}`;
    case "tenant.reactivated":
      return `Reactivated ${label}`;
    case "tenant.plan_changed":
      return `Changed ${label}'s plan: ${d.from} → ${d.to}${d.note ? ` (${d.note})` : ""}`;
    case "user.created":
      return `Added ${label} as ${d.role}`;
    case "user.updated":
      return `Updated ${label} — ${list({ role: "role", skill_tier: "skill tier", is_active: "status" })}`;
    case "user.reset_link_issued":
      return `Issued a password-reset link for ${label}`;
    case "user.password_reset_completed":
      return `${label} set a new password`;
    case "user.profile_edited": {
      const fields = ((d.fields as string[]) ?? []).map((f) => (f === "full_name" ? "name" : f));
      return `Corrected ${label}'s details (${fields.join(", ")})`;
    }
    case "user.profile_updated":
      return `${label} changed their name`;
    case "user.email_changed":
      return `${label} changed their email address`;
    case "user.data_exported":
      return `${label} downloaded their data`;
    case "user.deleted":
      return `An account was permanently deleted${d.role ? ` (${d.role})` : ""}`;
    case "tenant.deleted":
      return `Institution ${d.slug ?? ""} was permanently deleted`.replace("  ", " ");
    case "settings.updated":
      return `Changed sign-up policy — ${list({ registration_mode: "sign-up" })}`;
    default:
      return `${e.action} — ${label}`;
  }
}

const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "2-digit", minute: "2-digit",
  });

/**
 * A paged list of audit events. `load(before)` fetches a page of events
 * older than `before` (or the newest page when undefined). Changing
 * `resetKey` (e.g. a filter) starts over.
 */
export function AuditLog({
  load,
  showInstitution = false,
  pageSize = 50,
  resetKey = "",
}: {
  load: (before?: string) => Promise<AuditEvent[]>;
  showInstitution?: boolean;
  pageSize?: number;
  resetKey?: string;
}) {
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [loading, setLoading] = useState(true);
  const [more, setMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchPage = useCallback(
    async (before?: string) => {
      setLoading(true);
      setError(null);
      try {
        const page = await load(before);
        setEvents((prev) => (before ? [...prev, ...page] : page));
        setMore(page.length >= pageSize);
      } catch (e) {
        setError(e instanceof ApiError ? e.detail : "Couldn't load the activity log.");
      } finally {
        setLoading(false);
      }
    },
    [load, pageSize]
  );

  useEffect(() => {
    setEvents([]);
    fetchPage();
  }, [fetchPage, resetKey]);

  return (
    <div>
      {error && <p className="text-sm text-red-600 mb-2">{error}</p>}
      {!loading && !error && events.length === 0 && (
        <p className="text-sm text-slate-500">Nothing has been recorded yet.</p>
      )}
      <ul className="divide-y divide-slate-100">
        {events.map((e) => (
          <li key={e.id} className="py-2.5 flex items-start justify-between gap-4">
            <div className="min-w-0">
              <p className="text-sm text-slate-800">{describe(e)}</p>
              <p className="text-xs text-slate-400 mt-0.5">
                by {e.actor}
                {showInstitution && e.tenant_name ? ` · ${e.tenant_name}` : ""}
              </p>
            </div>
            <time className="text-xs text-slate-400 shrink-0" dateTime={e.created_at}>
              {when(e.created_at)}
            </time>
          </li>
        ))}
      </ul>
      {loading && <Loader2 className="w-4 h-4 animate-spin text-slate-400 mt-3" />}
      {!loading && more && (
        <Button
          size="sm"
          variant="outline"
          className="mt-3"
          onClick={() => fetchPage(events[events.length - 1]?.created_at)}
        >
          Load older
        </Button>
      )}
    </div>
  );
}
