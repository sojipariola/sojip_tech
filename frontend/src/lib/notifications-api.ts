import { apiFetch } from "./api-client";

export type Notification = {
  id: string;
  message: string;
  link: string | null;
  kind: string;
  is_read: boolean;
  created_at: string;
};

export function listNotifications(unreadOnly = false) {
  const q = unreadOnly ? "?unread_only=true" : "";
  return apiFetch<Notification[]>(`/notifications${q}`);
}

export function unreadCount() {
  return apiFetch<{ count: number }>("/notifications/unread-count");
}

export function markRead(notificationId: string) {
  return apiFetch<Notification>(`/notifications/${notificationId}/read`, { method: "POST" });
}

export function markAllRead() {
  return apiFetch<{ status: string }>("/notifications/read-all", { method: "POST" });
}
