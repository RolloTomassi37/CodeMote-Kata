import { Bookmark, CheckCircle2, ChevronLeft, ChevronRight, LoaderCircle, RefreshCw, Sparkles, XCircle } from "lucide-react";
import { useEffect, useState } from "react";
import { getAIExplanation } from "../lib/api";
import type { AIExplanation, AttemptResult, Question, Rating } from "../types";

interface Props {
  question: Question | null;
  index: number;
  total: number;
  selected: string | null;
  result: AttemptResult | null;
  seenBefore: boolean;
  attemptCount: number;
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
  const {
    question, index, total, selected, result, seenBefore, attemptCount,
    loading, saving, onSelect, onSubmit, onRate, onMove, onToggleFavorite,
  } = props;
  const [aiExplanation, setAIExplanation] = useState<AIExplanation | null>(null);
  const [aiLoading, setAILoading] = useState(false);
  const [aiError, setAIError] = useState<string | null>(null);

  useEffect(() => {
    setAIExplanation(null);
    setAILoading(false);
    setAIError(null);
  }, [question?.id, result?.id]);

  const loadAIExplanation = async (refresh = false) => {
    if (!question || !result || aiLoading) return;
    setAILoading(true);
    setAIError(null);
    try {
      setAIExplanation(await getAIExplanation(question.id, refresh));
    } catch (reason) {
      setAIError((reason as Error).message);
    } finally {
      setAILoading(false);
    }
  };

  if (loading && !question) return <div className="question-card loading-state">正在载入题库…</div>;
  if (!question) return <div className="question-card empty-state"><strong>没有匹配题目</strong><span>请调整年份、科目或搜索关键词</span></div>;

  return (
    <>
      <article className="question-card" aria-live="polite">
        <div className="question-top">
          <div className="chips">
            <span className="chip accent">单项选择</span>
            <span className="chip">{question.isRecall ? "回忆真题" : "历年真题"}</span>
            {question.verified ? <span className="chip success">已校验</span> : <span className="chip warning">待校验</span>}
            {seenBefore && <span className="chip seen">做过 {attemptCount} 次</span>}
          </div>
          <button className={question.favorite ? "icon-btn is-favorite" : "icon-btn"} type="button" onClick={onToggleFavorite} title="收藏本题" aria-label="收藏本题">
            <Bookmark size={18} fill={question.favorite ? "currentColor" : "none"} />
          </button>
        </div>

        <p className="question-index">QUESTION {String(index + 1).padStart(2, "0")}</p>
        <h2 className="question-title">{question.stem}</h2>
        <p className="question-note">{question.number} · {question.topic} · {question.year} {question.season}</p>

        <div className={result ? "options is-checked" : "options"} role="radiogroup" aria-label="答案选项">
          {Object.entries(question.options).map(([key, value]) => {
            const classes = ["option"];
            if (selected === key) classes.push("selected");
            if (result?.answer === key) classes.push("correct");
            if (result && selected === key && key !== result.answer) classes.push("wrong");
            return (
              <button key={key} className={classes.join(" ")} type="button" role="radio" aria-checked={selected === key} disabled={Boolean(result)} onClick={() => onSelect(key)}>
                <span className="option-letter">{key}</span>
                <span className="option-text">{value}</span>
                {result?.answer === key && <CheckCircle2 className="state-icon" />}
                {result && selected === key && key !== result.answer && <XCircle className="state-icon" />}
              </button>
            );
          })}
        </div>

        {question.isRecall && <aside className="memory-note">回忆真题按考后整理收录，题面措辞、选项顺序或题号可能与正式试卷存在差异。</aside>}

        {result && (
          <section className={result.correct ? "answer-panel correct-result" : "answer-panel wrong-result"}>
            <div className="answer-heading">
              {result.correct ? <CheckCircle2 /> : <XCircle />}
              <strong>{result.correct ? `回答正确 · 答案 ${result.answer}` : `回答错误 · 正确答案 ${result.answer}`}</strong>
            </div>
            <div className="analysis-section"><h3>原题解析</h3><p>{result.analysis}</p></div>
            {result.knowledgeZh && <div className="analysis-section knowledge-zh"><h3>知识点补充 · 中文</h3><p>{result.knowledgeZh}</p></div>}
            {result.knowledgeEn && <div className="analysis-section knowledge-en" lang="en"><h3>KNOWLEDGE NOTES · ENGLISH</h3><p>{result.knowledgeEn}</p></div>}
            <div className="analysis-section ai-analysis-section">
              <div className="ai-analysis-header">
                <div>
                  <span className="ai-kicker"><Sparkles size={15} />DEEPSEEK</span>
                  <h3>AI 深度解析</h3>
                </div>
                {aiExplanation && (
                  <button
                    className="icon-btn ai-refresh"
                    type="button"
                    disabled={aiLoading}
                    title="重新生成 AI 解析"
                    aria-label="重新生成 AI 解析"
                    onClick={() => void loadAIExplanation(true)}
                  >
                    <RefreshCw size={16} />
                  </button>
                )}
              </div>
              {!aiExplanation && !aiLoading && (
                <button className="btn ai-generate-button" type="button" onClick={() => void loadAIExplanation(false)}>
                  <Sparkles size={17} />AI 深度解析
                </button>
              )}
              {aiLoading && (
                <div className="ai-loading" role="status">
                  <LoaderCircle size={17} />DeepSeek 正在结合题目与已有解析生成补充说明…
                </div>
              )}
              {aiError && (
                <div className="ai-error" role="alert">
                  <span>{aiError}</span>
                  <button type="button" onClick={() => void loadAIExplanation(Boolean(aiExplanation))}>重试</button>
                </div>
              )}
              {aiExplanation && (
                <div className="ai-explanation-panel" aria-live="polite">
                  <p className="ai-explanation-content">{aiExplanation.content}</p>
                  <div className="ai-explanation-meta">
                    <span>{aiExplanation.model}</span>
                    <span>{aiExplanation.cached ? "读取缓存" : "刚刚生成"}</span>
                    <span>AI 内容仅作辅助，请以考试教材与标准答案为准</span>
                  </div>
                </div>
              )}
            </div>
            <footer>来源：{result.source}</footer>
            <div className="rating-section">
              <span>复习难度</span>
              <div className="rating-actions">
                {ratings.map((rating) => <button key={rating.key} className={`rating-button ${rating.key}`} type="button" disabled={saving} onClick={() => onRate(rating.key)}><small>{rating.time}</small>{rating.label}</button>)}
              </div>
            </div>
          </section>
        )}

        <footer className="question-actions">
          <div className="action-group">
            <button className="btn ghost" type="button" disabled={index === 0} onClick={() => onMove(index - 1)}><ChevronLeft size={17} />上一题</button>
            <button className={question.favorite ? "btn is-favorite" : "btn"} type="button" onClick={onToggleFavorite}><Bookmark size={17} fill={question.favorite ? "currentColor" : "none"} />{question.favorite ? "已收藏" : "收藏"}</button>
          </div>
          {!result ? (
            <button className="btn primary submit-button" type="button" disabled={!selected || saving} onClick={onSubmit}>{saving ? "正在提交" : "提交答案"}<ChevronRight size={17} /></button>
          ) : (
            <button className="btn primary next-button" type="button" disabled={index >= total - 1} onClick={() => onMove(index + 1)}>{index >= total - 1 ? "本组完成" : "下一题"}<ChevronRight size={17} /></button>
          )}
        </footer>
      </article>
      <div className="keyboard-hint">快捷键：<kbd>A</kbd>—<kbd>D</kbd> 选择答案 · <kbd>Enter</kbd> 提交 · <kbd>→</kbd> 下一题</div>
    </>
  );
}
