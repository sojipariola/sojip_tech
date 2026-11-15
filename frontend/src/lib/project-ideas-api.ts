import { apiFetch } from "./api-client";

export type IdeaCategory = {
  id: string;
  label: string;
  count: number;
};

export type IdeaSummary = {
  slug: string;
  num: number;
  title: string;
  category: string;
  problem: string;
  stack: string;
};

export type IdeaCatalogue = {
  categories: IdeaCategory[];
  ideas: IdeaSummary[];
};

export type IdeaCurriculum = {
  domain: string;
  beginner: string;
  intermediate: string;
  professional: string;
  regs: string;
};

export type IdeaDetail = IdeaSummary & {
  category_label: string;
  users: string;
  scaffold: string;
  tests: string;
  mvp: string;
  improvements: string;
  deploy: string;
  risk: string;
  curriculum: IdeaCurriculum;
  related: { slug: string; title: string }[];
};

export function listProjectIdeas() {
  return apiFetch<IdeaCatalogue>("/project-ideas");
}

export function getProjectIdea(slug: string) {
  return apiFetch<IdeaDetail>(`/project-ideas/${slug}`);
}

/**
 * True when every word typed appears somewhere in the idea's title, problem
 * or stack — so "water sensor" finds ideas mentioning both, in any order.
 */
export function ideaMatches(idea: IdeaSummary, query: string): boolean {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (words.length === 0) return true;
  const haystack = `${idea.title} ${idea.problem} ${idea.stack}`.toLowerCase();
  return words.every((w) => haystack.includes(w));
}

/**
 * The catalogue writes testing stages as one line: "1) Unit tests. 2) API
 * tests. 3) …". Split that into steps; anything not written that way comes
 * back as a single step, unchanged.
 */
export function splitStages(text: string): string[] {
  if (!/^\s*1\)\s/.test(text)) return [text.trim()];
  return text
    .split(/\s*\d+\)\s+/)
    .map((s) => s.trim())
    .filter(Boolean);
}
