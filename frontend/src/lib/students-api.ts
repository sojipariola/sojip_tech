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

export type StudentProject = {
  id: string;
  name: string;
  slug: string;
  current_phase: string;
  updated_at: string;
};

export function getStudentProjects(studentId: string) {
  return apiFetch<{ student: { id: string; full_name: string }; projects: StudentProject[] }>(
    `/users/students/${studentId}/projects`
  );
}

/** Lets the student know their work was looked at. Safe to call even
 * when the caller turns out to own the project — the backend no-ops. */
export function notifyProjectViewed(projectId: string) {
  return apiFetch<void>(`/projects/${projectId}/notify-viewed`, { method: "POST" });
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
