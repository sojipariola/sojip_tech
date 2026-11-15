import { apiFetch } from "./api-client";

export type SnippetGroupSummary = {
  slug: string;
  title: string;
  language: string;
  category: string;
  snippet_count: number;
};

export type Snippet = {
  label: string;
  code: string;
};

export type SnippetGroupDetail = {
  slug: string;
  title: string;
  language: string;
  category: string;
  snippets: Snippet[];
  project_solution: Snippet | null;
};

export function listSnippetGroups() {
  return apiFetch<SnippetGroupSummary[]>("/code-snippets");
}

export function getSnippetGroup(slug: string) {
  return apiFetch<SnippetGroupDetail>(`/code-snippets/${slug}`);
}
