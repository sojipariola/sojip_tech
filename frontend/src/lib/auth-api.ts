import { apiFetch } from "./api-client";

export function forgotPassword(payload: { tenant_slug: string; email: string }) {
  return apiFetch<{ message: string }>("/auth/forgot-password", {
    method: "POST",
    body: payload,
  });
}

export function resetPassword(payload: { token: string; new_password: string }) {
  return apiFetch<{ message: string }>("/auth/reset-password", {
    method: "POST",
    body: payload,
  });
}
