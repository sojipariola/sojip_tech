import { apiFetch } from "./api-client";

export type PhaseRushQuestion = {
  id: string;
  prompt: string;
  choices: string[];
  /** The round these choices were shuffled for; sent back on submit. */
  round_id?: string | null;
};

export type PhaseRushQuestionResult = {
  question_id: string;
  correct: boolean;
  correct_index: number;
  chosen_index: number;
  explanation: string;
};

export type PhaseRushResult = {
  id: string;
  phase: string;
  correct_count: number;
  total_questions: number;
  score: number;
  duration_seconds: number;
  results: PhaseRushQuestionResult[];
  created_at: string;
};

export type LeaderboardEntry = {
  user_id: string;
  user_name: string;
  phase: string;
  score: number;
  correct_count: number;
  total_questions: number;
  duration_seconds: number;
  created_at: string;
};

export function getPhaseRushQuestions(phase: string) {
  return apiFetch<PhaseRushQuestion[]>(`/games/phase-rush/${phase}/questions`);
}

export function submitPhaseRush(
  phase: string,
  payload: {
    question_ids: string[];
    answers: number[];
    duration_seconds: number;
    round_id?: string | null;
  }
) {
  return apiFetch<PhaseRushResult>(`/games/phase-rush/${phase}/submit`, {
    method: "POST",
    body: payload,
  });
}

export function getLeaderboard(phase?: string, limit = 10) {
  const params = new URLSearchParams();
  if (phase) params.set("phase", phase);
  params.set("limit", String(limit));
  return apiFetch<LeaderboardEntry[]>(`/games/leaderboard?${params}`);
}
