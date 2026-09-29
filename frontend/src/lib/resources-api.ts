import { apiFetch } from "./api-client";

export type ResourceLevel = "basics" | "intermediate" | "advanced";

export type Resource = {
  id: string;
  title: string;
  slug: string;
  description: string;
  category: string;
  resource_type: string;
  levels: ResourceLevel[];
  topics: string[];
  external_url: string | null;
  is_published: boolean;
  sort_order: number;
  created_at: string;
  updated_at: string;
};

export function getResources(params?: { category?: string; topic?: string }) {
  const qs = new URLSearchParams();
  if (params?.category) qs.set("category", params.category);
  if (params?.topic) qs.set("topic", params.topic);
  const suffix = qs.toString() ? `?${qs}` : "";
  return apiFetch<Resource[]>(`/resources${suffix}`);
}

export function getResourceCategories() {
  return apiFetch<string[]>("/resources/categories");
}
