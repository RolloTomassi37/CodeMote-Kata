import { ChevronLeft, ChevronRight, Star } from "lucide-react";
import type { AttemptResult, Question, Rating } from "../types";

interface Props {
  question: Question | null;
  index: number;
  total: number;
  selected: string | null;
  result: AttemptResult | null;
  loading: boolean;
  saving: boolean;
  onSelect: (key: string) => void;
  onSubmit: () => void;
  onRate: (rating: Rating) => void;
  onMove: (index: number) => void;
  onToggleFavorite: () => void;
}

const ratings: Array<{ key: Rating; time: string; label: string }> = [
  { key: "again", time: "<1 分钟", label: "重来" },
  { key: "hard", time: "<10 分钟", label: "困难" },
  { key: "good", time: "1 天", label: "良好" },
  { key: "easy", time: "3 天", label: "简单" },
];

export function QuestionCard(props: Props) {
  const { question, index, total, selected, result, loading, saving, onSelect, onSubmit, onRate, onMove, onToggleFavorite } = props;
  if (loading && !question) return <div className="question-card loading-state">正在载入题库…</div>;
  if (!question) return <div className="question-card empty-state"><strong>没有匹配题目</strong><span>请调整年份、来源或搜索关键词</span></div>;

  const [topicTitle, topicDetail = "系统架构设计师"] = question.topic.split("/").map((part) => part.trim());
  const progress = Math.round(((index + 1) / total) * 100);
  return (
    <article className="question-card" aria-live="polite">
      <header className="topic-banner">
        <div>
          <p className="eyebrow"><span />{question.year} {question.season} · {question.subject}</p>
          <h1>{topicTitle}</h1>
          <p>{topicDetail} · {question.isRecall ? "回忆真题" : "历年真题"}</p>
        </div>
        <div className="banner-count"><span>本组进度</span><strong>{index + 1} / {total}</strong></div>
      </header>

      <div className="question-meta">
        <div className="badges">
          <span className="badge">{question.year} {question.season}</span>
          <span className="badge subject-badge">{question.subject}</span>
          <span className={question.isRecall ? "badge memory" : "badge"}>{question.isRecall ? "回忆真题" : "历年真题"}</span>
          <span className={question.verified ? "badge verified status-badge" : "badge status-badge"}>{question.verified ? "已校验" : question.status}</span>
        </div>
        <button className={question.favorite ? "icon-button active" : "icon-button"} type="button" onClick={onToggleFavorite} title="收藏本题" aria-label="收藏本题">
          <Star size={19} fill={question.favorite ? "currentColor" : "none"} />
        </button>
      </div>

      <section className="question-body">
        <p className="section-label">QUESTION · SINGLE CHOICE</p>
        <p className="question-number">{question.number} · {question.topic}</p>
        <p className="question-stem">{question.stem}</p>
      </section>

      <div className="options">
        {Object.entries(question.options).map(([key, value]) => {
          const classes = ["option"];
          if (selected === key) classes.push("selected");
          if (result?.answer === key) classes.push("correct");
          if (result && selected === key && key !== result.answer) classes.push("wrong");
          return <button key={key} className={classes.join(" ")} type="button" disabled={Boolean(result)} onClick={() => onSelect(key)}><span className="option-key">{key}</span><span>{value}</span></button>;
        })}
      </div>

      {question.isRecall && <aside className="memory-note">回忆真题按真实考试后的整理收录，题面措辞、选项顺序或题号可能与正式试卷存在差异。</aside>}

      {result && (
        <section className="answer-panel">
          <p className="section-label">ANSWER · ANALYSIS</p>
          <div className="answer-summary"><strong className={result.correct ? "correct-text" : "wrong-text"}>{result.correct ? `回答正确 · 答案 ${result.answer}` : `回答错误 · 你选择 ${result.selected}，正确答案 ${result.answer}`}</strong></div>
          <h2>原题解析</h2>
          <p>{result.analysis}</p>
          <footer>来源：{result.source}</footer>
        </section>
      )}

      <div className="card-progress">
        <button className="nav-square" type="button" disabled={index === 0} onClick={() => onMove(index - 1)} title="上一题" aria-label="上一题"><ChevronLeft /></button>
        <div><div className="progress-head"><strong>{topicTitle}</strong><span>{index + 1} / {total}</span></div><div className="progress-track"><div className="progress-fill" style={{ width: `${progress}%` }} /></div></div>
        <button className="nav-square" type="button" disabled={index === total - 1} onClick={() => onMove(index + 1)} title="下一题" aria-label="下一题"><ChevronRight /></button>
      </div>

      <div className="question-actions">
        {!result ? <button className="submit-button" type="button" disabled={!selected || saving} onClick={onSubmit}>{saving ? "正在提交" : "确认答案"}</button> : (
          <div className="rating-actions" aria-label="复习难度">
            {ratings.map((rating) => <button key={rating.key} className={`rating-button ${rating.key}`} type="button" disabled={saving} onClick={() => onRate(rating.key)}><span>{rating.time}</span>{rating.label}</button>)}
          </div>
        )}
      </div>
    </article>
  );
}
