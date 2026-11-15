import { apiFetch } from "./api-client";

export type ConceptSummary = {
  slug: string;
  title: string;
  language: string;
  category: string;
  tagline: string;
};

export type ConceptSession = {
  title: string;
  note: string;
};

export type ConceptDetail = ConceptSummary & {
  overview: string;
  prerequisites: string[];
  objectives: string[];
  concepts: string[];
  sessions: ConceptSession[];
  resources: { label: string; url: string }[];
};

export function listConcepts() {
  return apiFetch<ConceptSummary[]>("/concepts");
}

export function getConcept(slug: string) {
  return apiFetch<ConceptDetail>(`/concepts/${slug}`);
}
