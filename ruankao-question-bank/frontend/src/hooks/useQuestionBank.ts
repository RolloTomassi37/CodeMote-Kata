import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  createPracticeSession, getActivePracticeSession, getPracticeMeta, getStats, rateAttempt,
  setFavorite, submitAttempt, updatePracticeSessionIndex,
} from "../lib/api";
import type {
  AttemptResult, PracticeCriteria, PracticeMeta, PracticeSession, Rating, Stats,
} from "../types";

const emptyStats: Stats = { answered: 0, correct: 0, accuracy: 0, favorites: 0 };
const emptyMeta: PracticeMeta = { years: [], topics: [], profiles: [], questionCount: 50 };
const defaultCriteria: PracticeCriteria = {
  mode: "default", profile: "balanced", recallOnly: false, favoriteOnly: false,
};

function selectionStorageKey(userID: number, sessionID: number) {
  return `codemote-practice-selections:${userID}:${sessionID}`;
}

function positionStorageKey(userID: number, sessionID: number) {
  return `codemote-practice-position:${userID}:${sessionID}`;
}

function readSelections(userID: number, sessionID: number) {
  try {
    return JSON.parse(localStorage.getItem(selectionStorageKey(userID, sessionID)) ?? "{}") as Record<string, string>;
  } catch {
    return {};
  }
}

function readPosition(userID: number, session: PracticeSession) {
  const stored = localStorage.getItem(positionStorageKey(userID, session.id));
  if (stored === null) return session.currentIndex;
  const localPosition = Number(stored);
  return Number.isInteger(localPosition) && localPosition >= 0 && localPosition < session.items.length
    ? localPosition
    : session.currentIndex;
}

export function useQuestionBank(userID: number | null, onRequireAuth: () => void) {
  const [meta, setMeta] = useState<PracticeMeta>(emptyMeta);
  const [stats, setStats] = useState<Stats>(emptyStats);
  const [session, setSession] = useState<PracticeSession | null>(null);
  const [criteria, setCriteria] = useState<PracticeCriteria>(defaultCriteria);
  const [index, setIndex] = useState(0);
  const [selected, setSelectedState] = useState<string | null>(null);
  const [result, setResult] = useState<AttemptResult | null>(null);
  const [draftSelections, setDraftSelections] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bootstrap = useRef<{ userID: number; promise: Promise<[PracticeSession, Stats]> } | null>(null);

  const refreshStats = useCallback(async () => {
    setStats(await getStats());
  }, [userID]);

  useEffect(() => {
    let active = true;
    getPracticeMeta().then((response) => {
      if (active) setMeta(response);
    }).catch((reason: Error) => {
      if (active) setError(reason.message);
    });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (userID === null) {
      setSession(null);
      setStats(emptyStats);
      setLoading(false);
      bootstrap.current = null;
      return;
    }
    let active = true;
    setLoading(true);
    setError(null);
    if (!bootstrap.current || bootstrap.current.userID !== userID) {
      bootstrap.current = {
        userID,
        promise: Promise.all([getActivePracticeSession(), getStats()]).then(async ([activeResponse, currentStats]) => [
          activeResponse.session ?? await createPracticeSession(defaultCriteria),
          currentStats,
        ]),
      };
    }
    bootstrap.current.promise
      .then(([currentSession, currentStats]) => {
        if (!active) return;
        const restoredIndex = readPosition(userID, currentSession);
        setSession(currentSession);
        setCriteria(currentSession.criteria);
        setIndex(restoredIndex);
        setDraftSelections(readSelections(userID, currentSession.id));
        setStats(currentStats);
        if (restoredIndex !== currentSession.currentIndex) {
          void updatePracticeSessionIndex(currentSession.id, restoredIndex).catch(() => undefined);
        }
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => { active = false; };
  }, [userID]);

  const items = session?.items ?? [];
  const questions = useMemo(() => items.map((item) => item.question), [items]);
  const currentItem = items[index] ?? null;
  const current = currentItem?.question ?? null;

  useEffect(() => {
    if (!currentItem) {
      setSelectedState(null);
      setResult(null);
      return;
    }
    const attempt = currentItem.sessionAttempt ?? null;
    setResult(attempt);
    setSelectedState(attempt?.selected ?? draftSelections[currentItem.question.id] ?? null);
  }, [currentItem, draftSelections]);

  const setSelected = useCallback((value: string) => {
    if (!current || result || userID === null || !session) return;
    setSelectedState(value);
    setDraftSelections((selections) => {
      const next = { ...selections, [current.id]: value };
      localStorage.setItem(selectionStorageKey(userID, session.id), JSON.stringify(next));
      return next;
    });
  }, [current, result, session, userID]);

  const moveTo = useCallback((next: number) => {
    if (!session || userID === null || next < 0 || next >= session.items.length) return;
    setIndex(next);
    setSession((currentSession) => currentSession ? { ...currentSession, currentIndex: next } : currentSession);
    localStorage.setItem(positionStorageKey(userID, session.id), String(next));
    void updatePracticeSessionIndex(session.id, next).catch((reason: Error) => setError(reason.message));
    window.scrollTo({ top: 0, behavior: "smooth" });
  }, [session, userID]);

  const submit = useCallback(async () => {
    if (!current || !currentItem || !selected || saving || result || !session) return;
    if (userID === null) {
      onRequireAuth();
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const attempt = await submitAttempt(current.id, selected, session.id);
      setResult(attempt);
      setSession((currentSession) => {
        if (!currentSession) return currentSession;
        return {
          ...currentSession,
          items: currentSession.items.map((item) => item.question.id === current.id ? {
            ...item, sessionAttempt: attempt, seenBefore: true, attemptCount: item.attemptCount + 1,
          } : item),
        };
      });
      await refreshStats();
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }, [current, currentItem, onRequireAuth, refreshStats, result, saving, selected, session, userID]);

  const rate = useCallback(async (rating: Rating) => {
    if (!result || saving) return;
    setSaving(true);
    try {
      await rateAttempt(result.id, rating);
      setResult({ ...result, rating });
      setSession((currentSession) => currentSession ? {
        ...currentSession,
        items: currentSession.items.map((item) => item.sessionAttempt?.id === result.id ? {
          ...item, sessionAttempt: { ...item.sessionAttempt, rating } as AttemptResult,
        } : item),
      } : currentSession);
      if (index < items.length - 1) moveTo(index + 1);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }, [index, items.length, moveTo, result, saving]);

  const toggleFavorite = useCallback(async () => {
    if (!current) return;
    if (userID === null) {
      onRequireAuth();
      return;
    }
    const favorite = !current.favorite;
    setSession((currentSession) => currentSession ? {
      ...currentSession,
      items: currentSession.items.map((item) => item.question.id === current.id ? {
        ...item, question: { ...item.question, favorite },
      } : item),
    } : currentSession);
    try {
      await setFavorite(current.id, favorite);
      await refreshStats();
    } catch (reason) {
      setSession((currentSession) => currentSession ? {
        ...currentSession,
        items: currentSession.items.map((item) => item.question.id === current.id ? {
          ...item, question: { ...item.question, favorite: !favorite },
        } : item),
      } : currentSession);
      setError((reason as Error).message);
    }
  }, [current, onRequireAuth, refreshStats, userID]);

  const generate = useCallback(async () => {
    if (userID === null) {
      onRequireAuth();
      return;
    }
    setSaving(true);
    setError(null);
    try {
      const next = await createPracticeSession(criteria);
      setSession(next);
      setIndex(next.currentIndex);
      setDraftSelections({});
      setSelectedState(null);
      setResult(null);
      localStorage.setItem(selectionStorageKey(userID, next.id), "{}");
      localStorage.setItem(positionStorageKey(userID, next.id), String(next.currentIndex));
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSaving(false);
    }
  }, [criteria, onRequireAuth, userID]);

  const answeredIds = useMemo(
    () => new Set(items.filter((item) => item.sessionAttempt).map((item) => item.question.id)),
    [items],
  );
  const wrongIds = useMemo(
    () => new Set(items.filter((item) => item.sessionAttempt && !item.sessionAttempt.correct).map((item) => item.question.id)),
    [items],
  );
  const seenIds = useMemo(
    () => new Set(items.filter((item) => item.seenBefore).map((item) => item.question.id)),
    [items],
  );

  return {
    session, items, questions, current, currentItem, meta, stats, criteria, setCriteria,
    index, selected, setSelected, result, loading, saving, error, setError, moveTo, submit,
    rate, toggleFavorite, generate, answeredIds, wrongIds, seenIds,
  };
}
