import { apiFetch } from "./api-client";

export type AuditEvent = {
  id: string;
  created_at: string;
  scope: "platform" | "institution" | "self" | string;
  actor: string;
  action: string;
  target_type: string;
  target_id: string | null;
  target_label: string;
  tenant_id: string | null;
  tenant_name: string | null;
  detail: Record<string, unknown>;
};

function qs(params: Record<string, string | number | undefined | null>) {
  const s = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) if (v != null && v !== "") s.set(k, String(v));
  const out = s.toString();
  return out ? `?${out}` : "";
}

/** Platform operators: every institution, or one via tenantId. */
export const fetchPlatformAudit = (o: { tenantId?: string; before?: string; limit?: number }) =>
  apiFetch<AuditEvent[]>(
    `/platform/audit${qs({ tenant_id: o.tenantId, before: o.before, limit: o.limit ?? 50 })}`
  );

/** Institution admins: their own institution's history. */
export const fetchInstitutionAudit = (o: { before?: string; limit?: number }) =>
  apiFetch<AuditEvent[]>(`/admin/audit${qs({ before: o.before, limit: o.limit ?? 50 })}`);
