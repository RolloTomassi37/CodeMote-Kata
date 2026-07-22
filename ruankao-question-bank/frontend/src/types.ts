export type ViewName = "practice" | "versions";
export type Rating = "again" | "hard" | "good" | "easy";

export interface Question {
  id: string;
  year: number;
  season: string;
  subject: string;
  number: string;
  topic: string;
  isRecall: boolean;
  verified: boolean;
  status: string;
  stem: string;
  options: Record<string, string>;
  favorite: boolean;
}

export interface AttemptResult {
  id: number;
  questionId: string;
  selected: string;
  correct: boolean;
  answer: string;
  analysis: string;
  knowledgeZh: string;
  knowledgeEn: string;
  source: string;
  rating?: Rating;
  answeredAt: string;
}

export interface Stats {
  answered: number;
  correct: number;
  accuracy: number;
  favorites: number;
}

export interface AppVersion {
  version: string;
  title: string;
  description: string;
  changes: string[];
  releasedAt: string;
}

export interface Meta {
  years: number[];
  subjects: string[];
}

export interface Filters {
  year: string;
  subject: string;
  recallOnly: boolean;
  favoriteOnly: boolean;
  search: string;
}
