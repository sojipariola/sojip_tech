import { apiFetch } from "./api-client";

export const ROLES = ["student", "teacher", "innovator", "admin"] as const;
export const SKILL_TIERS = [
  "beginner",
  "intermediate",
  "advanced",
  "professional",
  "expert",
] as const;

export type AdminUser = {
  id: string;
  email: string;
  full_name: string;
  role: string;
  skill_tier: string;
  is_active: boolean;
  registered_at: string;
};

export type TenantSettings = {
  name: string;
  slug: string;
  registration_mode: "open" | "invite_only" | string;
};

export const listAdminUsers = () => apiFetch<AdminUser[]>("/admin/users");

export const createAdminUser = (body: {
  email: string;
  full_name: string;
  role: string;
  skill_tier: string;
  password: string;
}) => apiFetch<AdminUser>("/admin/users", { method: "POST", body });

export const updateAdminUser = (
  id: string,
  body: {
    role?: string;
    skill_tier?: string;
    is_active?: boolean;
    full_name?: string;
    email?: string;
  }
) => apiFetch<AdminUser>(`/admin/users/${id}`, { method: "PATCH", body });

export const issueResetLink = (id: string) =>
  apiFetch<{ reset_link: string; expires_in_minutes: number }>(
    `/admin/users/${id}/reset-link`,
    { method: "POST" }
  );

export const getTenantSettings = () => apiFetch<TenantSettings>("/admin/settings");

export const updateTenantSettings = (body: { registration_mode: "open" | "invite_only" }) =>
  apiFetch<TenantSettings>("/admin/settings", { method: "PATCH", body });
