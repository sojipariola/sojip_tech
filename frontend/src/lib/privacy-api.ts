import { apiFetch, downloadFile } from "./api-client";

/** Downloads everything SOJIP holds about the signed-in person, as JSON. */
export const downloadMyData = () => downloadFile("/users/me/export", "sojip-data.json");

export type AccountDeletion = {
  deleted: boolean;
  message: string;
  github_revocation_requested: boolean;
};

/** Permanently deletes the signed-in person's account. Needs their password, or, when
 *  accounts live at Sojip Skillpath, their email address typed out. */
export const deleteMyAccount = (password: string, confirmEmail = "") =>
  apiFetch<AccountDeletion>("/users/me", {
    method: "DELETE", body: { password, confirm_email: confirmEmail },
  });

/** An institution admin erasing someone. Needs that person's email typed. */
export const deletePerson = (userId: string, confirmEmail: string) =>
  apiFetch<{ deleted: boolean }>(`/admin/users/${userId}`, {
    method: "DELETE",
    body: { confirm_email: confirmEmail },
  });

/** The platform closing an institution (must be suspended first). */
export const deleteInstitution = (tenantId: string, confirmSlug: string) =>
  apiFetch<{ deleted: boolean; people: number; projects: number }>(
    `/platform/tenants/${tenantId}`,
    { method: "DELETE", body: { confirm_slug: confirmSlug } }
  );
