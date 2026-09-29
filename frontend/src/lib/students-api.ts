import { apiFetch } from "./api-client";

export type StudentSummary = {
  id: string;
  full_name: string;
  email: string;
  skill_tier: string;
  project_count: number;
};

export function getStudents() {
  return apiFetch<StudentSummary[]>("/users/students");
}

export function pushProject(payload: {
  student_id: string;
  name: string;
  description?: string;
  tier?: string;
}) {
  return apiFetch(`/projects/push`, {
    method: "POST",
    body: payload,
  });
}
