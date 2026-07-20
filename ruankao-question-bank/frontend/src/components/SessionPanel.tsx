import type { Question } from "../types";

interface Props {
  questions: Question[];
  index: number;
  answeredIds: Set<string>;
  onMove: (index: number) => void;
}

export function SessionPanel({ questions, index, answeredIds, onMove }: Props) {
  const total = questions.length;
  const progress = total ? Math.round(((index + 1) / total) * 100) : 0;
  return (
    <aside className="session-panel" aria-label="本组状态">
      <h2>本组状态</h2>
      <div className="progress-track"><div className="progress-fill" style={{ width: `${progress}%` }} /></div>
      <div className="progress-head"><span>{total ? index + 1 : 0} / {total}</span><span>{progress}%</span></div>
      <div className="question-map">
        {questions.slice(0, 25).map((question, questionIndex) => <button key={question.id} className={`map-dot${index === questionIndex ? " current" : ""}${answeredIds.has(question.id) ? " answered" : ""}`} type="button" onClick={() => onMove(questionIndex)}>{questionIndex + 1}</button>)}
      </div>
      <div className="mini-list">
        <div><span>题目来源</span><strong>历年真题</strong></div>
        <div><span>当前科目</span><strong>{questions[index]?.subject ?? "--"}</strong></div>
        <div><span>服务端保存</span><strong>已开启</strong></div>
      </div>
    </aside>
  );
}
