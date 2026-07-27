export type ViewName = "practice" | "versions";
export type Rating = "again" | "hard" | "good" | "easy";
export type ExamSubject = "综合知识" | "案例分析" | "论文";
export type SubjectiveKind = "case" | "essay";
export type PracticeMode = "default" | "topic" | "year" | "custom";
export type PracticeProfile = "balanced" | "unseen" | "review" | "random";

export interface User {
  id: number;
  username: string;
  createdAt: string;
}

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

export interface AIExplanation {
  questionId: string;
  provider: "deepseek";
  model: string;
  promptVersion: number;
  content: string;
  cached: boolean;
  generatedAt: string;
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

export interface PracticeCriteria {
  mode: PracticeMode;
  profile: PracticeProfile;
  year?: number;
  topic?: string;
  recallOnly: boolean;
  favoriteOnly: boolean;
}

export interface PracticeTopic {
  name: string;
  count: number;
}

export interface PracticeMeta {
  years: number[];
  topics: PracticeTopic[];
  profiles: PracticeProfile[];
  questionCount: number;
}

export interface PracticeSessionItem {
  position: number;
  question: Question;
  seenBefore: boolean;
  attemptCount: number;
  sessionAttempt?: AttemptResult;
}

export interface PracticeSession {
  id: number;
  criteria: PracticeCriteria;
  randomSeed: number;
  questionCount: number;
  fallbackCount: number;
  currentIndex: number;
  items: PracticeSessionItem[];
  createdAt: string;
  updatedAt: string;
}

export interface SubjectCatalogEntry {
  subject: ExamSubject;
  kind: "objective" | "subjective";
  years: number[];
  publishedCount: number;
  draftCount: number;
}

export interface SubjectiveRequirement {
  id: string;
  label: string;
  prompt: string;
  maxScore?: number;
}

export interface SubjectiveAnswer {
  kind: SubjectiveKind;
  responses?: Record<string, string>;
  title?: string;
  abstract?: string;
  body?: string;
}

export interface ScoringPoint {
  requirementId?: string;
  text: string;
  score?: number;
}

export interface SubjectiveItem {
  id: string;
  paperId: string;
  year: number;
  season: string;
  subject: "案例分析" | "论文";
  itemNumber: string;
  itemType: SubjectiveKind;
  title: string;
  topic: string;
  prompt: string;
  requirements: SubjectiveRequirement[];
  isRecall: boolean;
  verified: boolean;
  status: string;
  source: string;
}

export interface SubjectiveDraft {
  itemId: string;
  answer: SubjectiveAnswer;
  elapsedSeconds: number;
  updatedAt: string;
}

export interface SubjectiveAttempt {
  id: number;
  itemId: string;
  answer: SubjectiveAnswer;
  referenceAnswer?: SubjectiveAnswer;
  scoringPoints?: ScoringPoint[];
  elapsedSeconds: number;
  rating?: Rating;
  submittedAt: string;
}
