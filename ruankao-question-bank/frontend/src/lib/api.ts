import type {
  AIExplanation, AppVersion, AttemptResult, ExamSubject, Filters, Meta, Question, Rating, Stats,
  PracticeCriteria, PracticeMeta, PracticeSession, SubjectCatalogEntry, SubjectiveAnswer,
  SubjectiveAttempt, SubjectiveDraft, SubjectiveItem, User,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE ?? "/api/v1";

export class APIError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "APIError";
    this.status = status;
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: "include",
    headers: { "Content-Type": "application/json", ...init?.headers },
  });
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/auth/")) {
      window.dispatchEvent(new Event("codemote:unauthorized"));
    }
    const body = await response.json().catch(() => ({ error: "请求失败" }));
    throw new APIError(body.error ?? `请求失败 (${response.status})`, response.status);
  }
  return response.json() as Promise<T>;
}

export async function getCurrentUser() {
  try {
    const response = await request<{ user: User }>("/auth/me");
    return response.user;
  } catch (reason) {
    if (reason instanceof APIError && reason.status === 401) return null;
    throw reason;
  }
}

export const register = (username: string, password: string) =>
  request<{ user: User }>("/auth/register", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });

export const login = (username: string, password: string) =>
  request<{ user: User }>("/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });

export const logout = () =>
  request<{ ok: boolean }>("/auth/logout", { method: "POST", body: "{}" });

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

export const submitAttempt = (questionId: string, selected: string, sessionId?: number) =>
  request<AttemptResult>(`/questions/${encodeURIComponent(questionId)}/attempts`, {
    method: "POST",
    body: JSON.stringify({ selected, rating: "", sessionId }),
  });

export const getPracticeMeta = () => request<PracticeMeta>("/practice/meta");

export const getActivePracticeSession = () =>
  request<{ session: PracticeSession | null }>("/practice-sessions/active");

export const createPracticeSession = (criteria: PracticeCriteria) =>
  request<PracticeSession>("/practice-sessions", {
    method: "POST",
    body: JSON.stringify(criteria),
  });

export const updatePracticeSessionIndex = (sessionId: number, currentIndex: number) =>
  request<{ currentIndex: number }>(`/practice-sessions/${sessionId}`, {
    method: "PATCH",
    body: JSON.stringify({ currentIndex }),
  });

export const getAIExplanation = (questionId: string, refresh = false) =>
  request<AIExplanation>(`/questions/${encodeURIComponent(questionId)}/ai-explanation`, {
    method: "POST",
    body: JSON.stringify({ refresh }),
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

export const getSubjectCatalog = () => request<{ subjects: SubjectCatalogEntry[] }>("/catalog");

export async function getSubjectiveItems(subject: ExamSubject, year = "", search = "", signal?: AbortSignal) {
  const params = new URLSearchParams({ subject });
  if (year) params.set("year", year);
  if (search.trim()) params.set("q", search.trim());
  return request<{ items: SubjectiveItem[]; total: number }>(`/subjective-items?${params}`, { signal });
}

export const getSubjectiveDraft = (itemId: string) =>
  request<{ draft: SubjectiveDraft | null }>(`/subjective-items/${encodeURIComponent(itemId)}/draft`);

export const saveSubjectiveDraft = (itemId: string, answer: SubjectiveAnswer, elapsedSeconds: number) =>
  request<SubjectiveDraft>(`/subjective-items/${encodeURIComponent(itemId)}/draft`, {
    method: "PUT",
    body: JSON.stringify({ answer, elapsedSeconds }),
  });

export const getSubjectiveAttempts = (itemId: string) =>
  request<{ items: SubjectiveAttempt[]; total: number }>(`/subjective-items/${encodeURIComponent(itemId)}/attempts`);

export const submitSubjectiveAttempt = (itemId: string, answer: SubjectiveAnswer, elapsedSeconds: number) =>
  request<SubjectiveAttempt>(`/subjective-items/${encodeURIComponent(itemId)}/attempts`, {
    method: "POST",
    body: JSON.stringify({ answer, elapsedSeconds, rating: "" }),
  });

export const rateSubjectiveAttempt = (attemptId: number, rating: Rating) =>
  request<{ rating: Rating }>(`/subjective-attempts/${attemptId}/rating`, {
    method: "PUT",
    body: JSON.stringify({ rating }),
  });
