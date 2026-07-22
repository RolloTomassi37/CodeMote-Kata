import { useCallback, useEffect, useRef, useState } from "react";
import {
  getSubjectiveAttempts, getSubjectiveDraft, getSubjectiveItems, rateSubjectiveAttempt,
  saveSubjectiveDraft, submitSubjectiveAttempt,
} from "../lib/api";
import type { ExamSubject, Rating, SubjectiveAnswer, SubjectiveAttempt, SubjectiveItem } from "../types";

type SubjectiveSubject = Exclude<ExamSubject, "综合知识">;
export type DraftState = "idle" | "unsaved" | "saving" | "saved" | "error";

function emptyAnswer(item: SubjectiveItem | null): SubjectiveAnswer {
  if (!item || item.itemType === "case") {
    return { kind: "case", responses: Object.fromEntries((item?.requirements ?? []).map((requirement) => [requirement.id, ""])) };
  }
  return { kind: "essay", title: item.title, abstract: "", body: "" };
}

function hasContent(answer: SubjectiveAnswer) {
  if (answer.kind === "case") return Object.values(answer.responses ?? {}).some((value) => value.trim());
  return Boolean(answer.title?.trim() || answer.abstract?.trim() || answer.body?.trim());
}

function isComplete(item: SubjectiveItem, answer: SubjectiveAnswer) {
  if (item.itemType === "case") {
    return item.requirements.every((requirement) => answer.responses?.[requirement.id]?.trim());
  }
  return Boolean(answer.title?.trim() && answer.abstract?.trim() && answer.body?.trim());
}

export function useSubjectivePractice(subject: SubjectiveSubject) {
  const [items, setItems] = useState<SubjectiveItem[]>([]);
  const [year, setYear] = useState("");
  const [search, setSearch] = useState("");
  const [index, setIndex] = useState(0);
  const [answer, setAnswer] = useState<SubjectiveAnswer>(() => emptyAnswer(null));
  const [attempt, setAttempt] = useState<SubjectiveAttempt | null>(null);
  const [history, setHistory] = useState<SubjectiveAttempt[]>([]);
  const [answeredIds, setAnsweredIds] = useState<Set<string>>(() => new Set());
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [draftState, setDraftState] = useState<DraftState>("idle");
  const [draftReady, setDraftReady] = useState(false);
  const [revision, setRevision] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const elapsedBase = useRef(0);
  const startedAt = useRef(Date.now());

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const response = await getSubjectiveItems(subject, year, search, controller.signal);
        setItems(response.items);
        setIndex(0);
      } catch (reason) {
        if ((reason as Error).name !== "AbortError") setError((reason as Error).message);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, search ? 220 : 0);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [search, subject, year]);

  const current = items[index] ?? null;

  useEffect(() => {
    let active = true;
    setDraftReady(false);
    setAttempt(null);
    setHistory([]);
    setRevision(0);
    setDraftState("idle");
    elapsedBase.current = 0;
    startedAt.current = Date.now();
    if (!current) {
      setAnswer(emptyAnswer(null));
      return () => { active = false; };
    }
    Promise.all([getSubjectiveDraft(current.id), getSubjectiveAttempts(current.id)])
      .then(([draftResponse, attemptsResponse]) => {
        if (!active) return;
        const draft = draftResponse.draft;
        setAnswer(draft?.answer ?? emptyAnswer(current));
        elapsedBase.current = draft?.elapsedSeconds ?? 0;
        setHistory(attemptsResponse.items);
        if (attemptsResponse.items.length) setAnsweredIds((ids) => new Set(ids).add(current.id));
        setDraftReady(true);
        if (draft) setDraftState("saved");
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message);
      });
    return () => { active = false; };
  }, [current]);

  const elapsedSeconds = useCallback(
    () => elapsedBase.current + Math.max(0, Math.floor((Date.now() - startedAt.current) / 1000)),
    [],
  );

  useEffect(() => {
    if (!current || !draftReady || revision === 0 || !hasContent(answer) || attempt || saving) return;
    let active = true;
    const timer = window.setTimeout(async () => {
      setDraftState("saving");
      try {
        const draft = await saveSubjectiveDraft(current.id, answer, elapsedSeconds());
        if (!active) return;
        elapsedBase.current = draft.elapsedSeconds;
        startedAt.current = Date.now();
        setDraftState("saved");
      } catch (reason) {
        if (!active) return;
        setDraftState("error");
        setError((reason as Error).message);
      }
    }, 1000);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [answer, attempt, current, draftReady, elapsedSeconds, revision, saving]);

  const updateAnswer = useCallback((next: SubjectiveAnswer) => {
    setAnswer(next);
    setRevision((value) => value + 1);
    setDraftState("unsaved");
  }, []);

  const moveTo = useCallback((next: number) => {
    if (next < 0 || next >= items.length) return;
    setIndex(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [items.length]);

  const submit = useCallback(async () => {
    if (!current || saving || attempt) return;
    if (!isComplete(current, answer)) {
      setError(current.itemType === "case" ? "请先完成所有小问再提交" : "请先完成标题、摘要和正文再提交");
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const result = await submitSubjectiveAttempt(current.id, answer, elapsedSeconds());
      setAttempt(result);
      setHistory((records) => [result, ...records.filter((record) => record.id !== result.id)]);
      setAnsweredIds((ids) => new Set(ids).add(current.id));
      setDraftState("idle");
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }, [answer, attempt, current, elapsedSeconds, saving]);

  const rate = useCallback(async (rating: Rating) => {
    if (!attempt || saving) return;
    setSaving(true);
    try {
      await rateSubjectiveAttempt(attempt.id, rating);
      setAttempt({ ...attempt, rating });
      setHistory((records) => records.map((record) => record.id === attempt.id ? { ...record, rating } : record));
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }, [attempt, saving]);

  return {
    items, current, year, setYear, search, setSearch, index, answer, updateAnswer, attempt, history,
    loading, saving, draftState, error, setError, moveTo, submit, rate, answeredIds,
  };
}
