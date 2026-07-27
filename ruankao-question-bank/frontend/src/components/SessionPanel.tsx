import { useEffect, useMemo, useState } from "react";
import { Pause, Play } from "lucide-react";
import type { Question, Stats } from "../types";

interface Props {
  questions: Question[];
  index: number;
  answeredIds: Set<string>;
  wrongIds: Set<string>;
  seenIds: Set<string>;
  stats: Stats;
  onMove: (index: number) => void;
}

export function SessionPanel({ questions, index, answeredIds, wrongIds, seenIds, stats, onMove }: Props) {
  const [seconds, setSeconds] = useState(0);
  const [running, setRunning] = useState(true);
  useEffect(() => {
    if (!running) return;
    const timer = window.setInterval(() => setSeconds((value) => value + 1), 1000);
    return () => window.clearInterval(timer);
  }, [running]);
  useEffect(() => setSeconds(0), [questions]);

  const formattedTime = `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
  const pageStart = Math.floor(index / 25) * 25;
  const visibleQuestions = useMemo(() => questions.slice(pageStart, pageStart + 25), [pageStart, questions]);
  const sessionAnswered = questions.reduce((count, question) => count + Number(answeredIds.has(question.id)), 0);
  const accuracy = stats.answered ? `${Math.round(stats.accuracy * 100)}%` : "--";

  return (
    <aside className="right-column" aria-label="答题信息">
      <section className="side-card timer-card">
        <div className="timer-head">
          <div><h2>本次用时</h2><p>{running ? "保持自己的节奏" : "计时已暂停"}</p></div>
          <button className={running ? "icon-btn" : "icon-btn is-active"} type="button" onClick={() => setRunning((value) => !value)} title={running ? "暂停计时" : "继续计时"} aria-label={running ? "暂停计时" : "继续计时"}>
            {running ? <Pause size={17} /> : <Play size={17} />}
          </button>
        </div>
        <strong className="timer-value">{formattedTime}</strong>
        <span className="timer-label">当前练习已完成 {sessionAnswered} 题</span>
        <div className="timer-line"><span style={{ width: `${questions.length ? (sessionAnswered / questions.length) * 100 : 0}%` }} /></div>
      </section>

      <section className="side-card answer-card">
        <div className="answer-head"><h2>答题卡</h2><span>已答 {sessionAnswered} 题</span></div>
        <div className="question-grid" aria-label="题号导航">
          {visibleQuestions.map((question, offset) => {
            const questionIndex = pageStart + offset;
            const isWrong = wrongIds.has(question.id);
            const isAnswered = answeredIds.has(question.id);
            const isCorrect = isAnswered && !isWrong;
            const answerState = isWrong ? "，答错" : isCorrect ? "，答对" : "";
            return <button key={question.id} className={`q-dot${index === questionIndex ? " current" : ""}${isAnswered ? " answered" : ""}${isCorrect ? " correct" : ""}${isWrong ? " wrong" : ""}${seenIds.has(question.id) ? " seen" : ""}`} type="button" onClick={() => onMove(questionIndex)} aria-label={`第 ${questionIndex + 1} 题${answerState}`}>{questionIndex + 1}</button>;
          })}
        </div>
        <div className="legend"><span><i className="correct" />答对</span><span><i className="wrong" />答错</span><span><i className="seen" />历史做过</span><span><i className="current" />当前题</span></div>
      </section>

      <section className="side-card stats-card">
        <h2>学习表现</h2>
        <div className="stat-list">
          <div><span>累计完成</span><strong>{stats.answered} 题</strong></div>
          <div><span>正确率</span><strong className="accuracy">{accuracy}</strong></div>
          <div><span>收藏题目</span><strong>{stats.favorites} 题</strong></div>
        </div>
      </section>
    </aside>
  );
}
