import type { AppVersion, AttemptResult, Filters, Meta, Question, Rating, Stats } from "../types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api/v1";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({ error: "请求失败" }));
    throw new Error(body.error ?? `请求失败 (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export async function getQuestions(filters: Filters, signal?: AbortSignal) {
  const params = new URLSearchParams();
  if (filters.year) params.set("year", filters.year);
  if (filters.subject) params.set("subject", filters.subject);
  if (filters.recallOnly) params.set("recall", "true");
  if (filters.favoriteOnly) params.set("favorite", "true");
  if (filters.search.trim()) params.set("q", filters.search.trim());
  return request<{ items: Question[]; total: number }>(`/questions?${params}`, { signal });
}

export const getMeta = () => request<Meta>("/meta");
export const getStats = () => request<Stats>("/stats");
export const getVersions = () => request<{ items: AppVersion[]; total: number }>("/versions");

export const submitAttempt = (questionId: string, selected: string) =>
  request<AttemptResult>(`/questions/${encodeURIComponent(questionId)}/attempts`, {
    method: "POST",
    body: JSON.stringify({ selected, rating: "" }),
  });

export const rateAttempt = (attemptId: number, rating: Rating) =>
  request<{ rating: Rating }>(`/attempts/${attemptId}/rating`, {
    method: "PUT",
    body: JSON.stringify({ rating }),
  });

export const setFavorite = (questionId: string, favorite: boolean) =>
  request<{ favorite: boolean }>(`/questions/${encodeURIComponent(questionId)}/favorite`, {
    method: "PUT",
    body: JSON.stringify({ favorite }),
  });
