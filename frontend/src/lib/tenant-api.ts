import { apiFetch } from "./api-client";

export type TenantOption = {
  slug: string;
  name: string;
  registration_mode: "open" | "invite_only" | string;
};

/** Public — no auth required. Powers the login page's Institution picker. */
export function getPublicTenants() {
  return apiFetch<TenantOption[]>("/tenants/public");
}
