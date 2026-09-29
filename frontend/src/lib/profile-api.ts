import { apiFetch, apiUpload } from "./api-client";
import type { User } from "@/store/authStore";

export function uploadAvatar(file: File) {
  return apiUpload<User>("/users/me/avatar", file);
}

export function removeAvatar() {
  return apiFetch<User>("/users/me/avatar", { method: "DELETE" });
}

/** Correct your own name. Returns the updated profile. */
export function updateMyName(fullName: string) {
  return apiFetch<User>("/users/me", { method: "PATCH", body: { full_name: fullName } });
}

/** Ask to change your sign-in email. A confirmation link goes to the NEW
 *  address; nothing changes until it's followed. Needs your password. */
export function requestEmailChange(newEmail: string, password: string) {
  return apiFetch<{ message: string }>("/users/me/email-change", {
    method: "POST",
    body: { new_email: newEmail, password },
  });
}

/** Finish the change with the token from the emailed link. */
export function confirmEmailChange(token: string) {
  return apiFetch<{ message: string }>("/auth/confirm-email-change", {
    method: "POST",
    body: { token },
  });
}
