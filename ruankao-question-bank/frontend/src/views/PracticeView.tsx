import { useEffect } from "react";
import { FiltersPanel } from "../components/FiltersPanel";
import { QuestionCard } from "../components/QuestionCard";
import { SessionPanel } from "../components/SessionPanel";
import { useQuestionBank } from "../hooks/useQuestionBank";
import type { Stats } from "../types";

export function PracticeView({ onStatsChange }: { onStatsChange: (stats: Stats) => void }) {
  const bank = useQuestionBank();
  useEffect(() => onStatsChange(bank.stats), [bank.stats, onStatsChange]);
  useEffect(() => {
    const handleKey = (event: KeyboardEvent) => {
      if (event.target instanceof HTMLInputElement || event.target instanceof HTMLSelectElement) return;
      const key = event.key.toUpperCase();
      if (["A", "B", "C", "D"].includes(key) && !bank.result) bank.setSelected(key);
      if (event.key === "Enter") void bank.submit();
      if (event.key === "ArrowLeft") bank.moveTo(bank.index - 1);
      if (event.key === "ArrowRight") bank.moveTo(bank.index + 1);
    };
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [bank]);

  return (
    <div className="practice-page">
      <FiltersPanel filters={bank.filters} meta={bank.meta} onChange={bank.setFilters} />
      <div className="practice-grid">
        <main className="main-column">
          <header className="session-head">
            <div>
              <h1>系统架构真题训练</h1>
              <p>{bank.current ? `${bank.current.year} ${bank.current.season} · ${bank.current.subject}` : "正在准备题目"} · 共 {bank.questions.length} 题</p>
            </div>
            <div className="session-progress">
              <strong>{bank.questions.length ? bank.index + 1 : 0} / {bank.questions.length}</strong>
              <div className="progress-track"><div className="progress-fill" style={{ width: `${bank.questions.length ? ((bank.index + 1) / bank.questions.length) * 100 : 0}%` }} /></div>
            </div>
          </header>
          {bank.error && <div className="error-banner" role="alert"><span>{bank.error}</span><button type="button" onClick={() => bank.setError(null)}>关闭</button></div>}
          <QuestionCard question={bank.current} index={bank.index} total={bank.questions.length} selected={bank.selected} result={bank.result} loading={bank.loading} saving={bank.saving} onSelect={bank.setSelected} onSubmit={() => void bank.submit()} onRate={(rating) => void bank.rate(rating)} onMove={bank.moveTo} onToggleFavorite={() => void bank.toggleFavorite()} />
        </main>
        <SessionPanel questions={bank.questions} index={bank.index} answeredIds={bank.answeredIds} stats={bank.stats} onMove={bank.moveTo} />
      </div>
    </div>
  );
}
