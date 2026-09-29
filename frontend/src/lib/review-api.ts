import { apiFetch } from "./api-client";

export type LeanCanvas = {
  problem: string | null;
  solution: string | null;
  unique_value: string | null;
  unfair_advantage: string | null;
};

export type ReviewQueueItem = {
  project_id: string;
  project_name: string;
  project_slug: string;
  owner_name: string;
  validation_count: number;
  canvas: LeanCanvas | null;
};

export function getReviewQueue(limit = 10) {
  return apiFetch<ReviewQueueItem[]>(`/projects/review-queue?limit=${limit}`);
}

export function submitValidation(projectId: string, comment: string) {
  return apiFetch(`/projects/${projectId}/validations`, {
    method: "POST",
    body: { comment },
  });
}
