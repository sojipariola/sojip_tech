import { apiFetch } from "./api-client";

export type TenantOverview = {
  id: string;
  name: string;
  slug: string;
  is_active: boolean;
  registration_mode: "open" | "invite_only" | string;
  registered_at: string;
  user_count: number;
  project_count: number;
  admin_emails: string[];
  plan_slug: string | null;
  plan_name: string | null;
  plan_interval: string | null;
  subscription_status: string | null;
  subscription_started_at: string | null;
  current_period_end: string | null;
};

export type PlatformUser = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  skill_tier: string;
  is_active: boolean;
  is_platform_admin: boolean;
  registered_at: string;
};

export type ResetLink = { reset_link: string; expires_in_minutes: number };

export type NewTenant = {
  name: string;
  slug: string;
  admin_email: string;
  admin_full_name: string;
  admin_password: string;
  plan_slug: string;
  registration_mode: "open" | "invite_only";
};

export const listTenants = () => apiFetch<TenantOverview[]>("/platform/tenants");

export const createTenant = (body: NewTenant) =>
  apiFetch<TenantOverview>("/platform/tenants", { method: "POST", body });

export const updateTenant = (
  id: string,
  body: { name?: string; registration_mode?: "open" | "invite_only" }
) => apiFetch<TenantOverview>(`/platform/tenants/${id}`, { method: "PATCH", body });

export const suspendTenant = (id: string) =>
  apiFetch<TenantOverview>(`/platform/tenants/${id}/suspend`, { method: "POST" });

export const reactivateTenant = (id: string) =>
  apiFetch<TenantOverview>(`/platform/tenants/${id}/reactivate`, { method: "POST" });

export const changeTenantPlan = (id: string, plan_slug: string, note?: string) =>
  apiFetch<TenantOverview>(`/platform/tenants/${id}/plan`, {
    method: "PUT",
    body: { plan_slug, note },
  });

export const listTenantUsers = (id: string) =>
  apiFetch<PlatformUser[]>(`/platform/tenants/${id}/users`);

export const issueTenantUserResetLink = (tenantId: string, userId: string) =>
  apiFetch<ResetLink>(`/platform/tenants/${tenantId}/users/${userId}/reset-link`, {
    method: "POST",
  });
