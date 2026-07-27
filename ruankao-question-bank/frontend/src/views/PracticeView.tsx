import { BookOpenCheck, FileSearch, LogIn, PenLine } from "lucide-react";
import { useEffect, useState } from "react";
import { FiltersPanel } from "../components/FiltersPanel";
import { QuestionCard } from "../components/QuestionCard";
import { SessionPanel } from "../components/SessionPanel";
import { SubjectivePractice } from "../components/SubjectivePractice";
import { useQuestionBank } from "../hooks/useQuestionBank";
import { getSubjectCatalog } from "../lib/api";
import type { ExamSubject, Stats, SubjectCatalogEntry, User } from "../types";

const subjects: Array<{ value: ExamSubject; label: string; hint: string; icon: typeof BookOpenCheck }> = [
  { value: "综合知识", label: "综合知识", hint: "选择题", icon: BookOpenCheck },
  { value: "案例分析", label: "案例分析", hint: "分问作答", icon: FileSearch },
  { value: "论文", label: "论文", hint: "摘要与正文", icon: PenLine },
];

interface Props {
  user: User | null;
  onRequireAuth: () => void;
  onStatsChange: (stats: Stats) => void;
}

export function PracticeView({ user, onRequireAuth, onStatsChange }: Props) {
  const bank = useQuestionBank(user?.id ?? null, onRequireAuth);
  const [activeSubject, setActiveSubject] = useState<ExamSubject>("综合知识");
  const [catalog, setCatalog] = useState<SubjectCatalogEntry[]>([]);
  useEffect(() => onStatsChange(bank.stats), [bank.stats, onStatsChange]);
  useEffect(() => {
    getSubjectCatalog().then((response) => setCatalog(response.subjects)).catch((reason: Error) => bank.setError(reason.message));
  }, [bank.setError]);
  useEffect(() => {
    if (activeSubject !== "综合知识") return;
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
  }, [activeSubject, bank]);
  const generatePaper = () => {
    if (bank.answeredIds.size > 0 && !window.confirm("当前试卷已有作答记录，确认生成一套新试卷吗？")) return;
    void bank.generate();
  };

  return (
    <div className="practice-page">
      <div className="subject-tabs" role="tablist" aria-label="软考科目">
        {subjects.map((subject) => {
          const Icon = subject.icon;
          const entry = catalog.find((item) => item.subject === subject.value);
          const count = entry?.publishedCount ?? (subject.value === "综合知识" ? bank.questions.length : 0);
          return (
            <button className={`subject-tab ${activeSubject === subject.value ? "active" : ""}`} role="tab" aria-selected={activeSubject === subject.value} type="button" key={subject.value} onClick={() => setActiveSubject(subject.value)}>
              <Icon size={19} /><span><strong>{subject.label}</strong><small>{subject.hint} · {count}</small></span>
            </button>
          );
        })}
      </div>

      {activeSubject === "综合知识" && user ? (
        <>
          <FiltersPanel
            criteria={bank.criteria}
            meta={bank.meta}
            session={bank.session}
            saving={bank.saving}
            onChange={bank.setCriteria}
            onGenerate={generatePaper}
          />
          <div className="practice-grid">
            <main className="main-column">
              <header className="session-head">
                <div>
                  <h1>综合知识 · 50 题随机卷</h1>
                  <p>{bank.current ? `${bank.current.year} ${bank.current.season} · ${bank.current.topic}` : "正在生成试卷"} · 共 {bank.questions.length} 题</p>
                </div>
                <div className="session-progress">
                  <strong>{bank.questions.length ? bank.index + 1 : 0} / {bank.questions.length}</strong>
                  <div className="progress-track"><div className="progress-fill" style={{ width: `${bank.questions.length ? ((bank.index + 1) / bank.questions.length) * 100 : 0}%` }} /></div>
                </div>
              </header>
              {bank.error && <div className="error-banner" role="alert"><span>{bank.error}</span><button type="button" onClick={() => bank.setError(null)}>关闭</button></div>}
              <QuestionCard
                question={bank.current}
                index={bank.index}
                total={bank.questions.length}
                selected={bank.selected}
                result={bank.result}
                seenBefore={bank.currentItem?.seenBefore ?? false}
                attemptCount={bank.currentItem?.attemptCount ?? 0}
                loading={bank.loading}
                saving={bank.saving}
                onSelect={bank.setSelected}
                onSubmit={() => void bank.submit()}
                onRate={(rating) => void bank.rate(rating)}
                onMove={bank.moveTo}
                onToggleFavorite={() => void bank.toggleFavorite()}
              />
            </main>
            <SessionPanel questions={bank.questions} index={bank.index} answeredIds={bank.answeredIds} wrongIds={bank.wrongIds} seenIds={bank.seenIds} stats={bank.stats} onMove={bank.moveTo} />
          </div>
        </>
      ) : activeSubject !== "综合知识" && user ? (
        <SubjectivePractice subject={activeSubject} catalog={catalog.find((item) => item.subject === activeSubject)} />
      ) : (
        <section className="account-required" aria-labelledby="account-required-title">
          <div>
            <LogIn size={24} aria-hidden="true" />
            <h2 id="account-required-title">登录后开始{activeSubject}</h2>
            <p>{activeSubject === "综合知识" ? "随机试卷、当前进度和已刷记录都会独立保存在你的账号下。" : "草稿、提交历史、学习时长和自评都会独立保存在你的账号下。"}</p>
            <button className="primary-button" type="button" onClick={onRequireAuth}>
              <LogIn size={16} />登录学习账号
            </button>
          </div>
        </section>
      )}
    </div>
  );
}
