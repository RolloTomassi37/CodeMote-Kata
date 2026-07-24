import { useCallback, useEffect, useState } from "react";
import { getMeta, getQuestions, getStats, rateAttempt, setFavorite, submitAttempt } from "../lib/api";
import type { AttemptResult, Filters, Meta, Question, Rating, Stats } from "../types";

const initialFilters: Filters = { year: "", subject: "", recallOnly: false, favoriteOnly: false, search: "" };
const emptyStats: Stats = { answered: 0, correct: 0, accuracy: 0, favorites: 0 };

export function useQuestionBank(userID: number | null, onRequireAuth: () => void) {
  const [questions, setQuestions] = useState<Question[]>([]);
  const [meta, setMeta] = useState<Meta>({ years: [], subjects: [] });
  const [stats, setStats] = useState<Stats>(emptyStats);
  const [filters, setFilters] = useState<Filters>(initialFilters);
  const [index, setIndex] = useState(0);
  const [selected, setSelected] = useState<string | null>(null);
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [answeredIds, setAnsweredIds] = useState<Set<string>>(() => new Set());

  const refreshStats = useCallback(async () => {
    setStats(await getStats());
  }, [userID]);

  useEffect(() => {
    if (userID !== null) return;
    setFilters((current) => current.favoriteOnly ? { ...current, favoriteOnly: false } : current);
  }, [userID]);

  useEffect(() => {
    Promise.all([getMeta(), refreshStats()]).then(([catalog]) => setMeta(catalog)).catch((reason: Error) => setError(reason.message));
  }, [refreshStats]);

  useEffect(() => {
    const controller = new AbortController();
    const timer = window.setTimeout(async () => {
      setLoading(true);
      setError(null);
      try {
        const response = await getQuestions(filters, controller.signal);
        setQuestions(response.items);
        setIndex(0);
        setSelected(null);
        setResult(null);
      } catch (reason) {
        if ((reason as Error).name !== "AbortError") setError((reason as Error).message);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, filters.search ? 220 : 0);
    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [filters, userID]);

  const current = questions[index] ?? null;
  const moveTo = useCallback((next: number) => {
    if (next < 0 || next >= questions.length) return;
    setIndex(next);
    setSelected(null);
    setResult(null);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [questions.length]);

  const submit = useCallback(async () => {
    if (!current || !selected || saving || result) return;
    setSaving(true);
    setError(null);
    try {
      setResult(await submitAttempt(current.id, selected));
      setAnsweredIds((ids) => new Set(ids).add(current.id));
      await refreshStats();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }, [current, refreshStats, result, saving, selected]);

  const rate = useCallback(async (rating: Rating) => {
    if (!result || saving) return;
    setSaving(true);
    try {
      await rateAttempt(result.id, rating);
      if (index < questions.length - 1) moveTo(index + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }, [index, moveTo, questions.length, result, saving]);

  const toggleFavorite = useCallback(async () => {
    if (!current) return;
    if (userID === null) {
      onRequireAuth();
      return;
    }
    const favorite = !current.favorite;
    setQuestions((items) => items.map((item) => item.id === current.id ? { ...item, favorite } : item));
    try {
      await setFavorite(current.id, favorite);
      await refreshStats();
    } catch (reason) {
      setQuestions((items) => items.map((item) => item.id === current.id ? { ...item, favorite: !favorite } : item));
      setError((reason as Error).message);
    }
  }, [current, onRequireAuth, refreshStats, userID]);

  return {
    questions, current, meta, stats, filters, setFilters, index, selected, setSelected,
    result, loading, saving, error, setError, moveTo, submit, rate, toggleFavorite, answeredIds,
  };
}
