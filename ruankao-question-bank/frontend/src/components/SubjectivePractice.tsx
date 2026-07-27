import {
  Check, ChevronLeft, ChevronRight, Clock3, FileText, History, Save, Search, Send,
} from "lucide-react";
import { useSubjectivePractice, type DraftState } from "../hooks/useSubjectivePractice";
import type { ExamSubject, Rating, SubjectCatalogEntry, SubjectiveAnswer, SubjectiveAttempt } from "../types";

type SubjectiveSubject = Exclude<ExamSubject, "综合知识">;

const ratingLabels: Array<{ value: Rating; label: string; hint: string }> = [
  { value: "again", label: "重来", hint: "需重新梳理" },
  { value: "hard", label: "困难", hint: "掌握不稳" },
  { value: "good", label: "良好", hint: "基本掌握" },
  { value: "easy", label: "简单", hint: "可以迁移" },
];

const draftLabels: Record<DraftState, string> = {
  idle: "未编辑",
  unsaved: "等待保存",
  saving: "正在保存",
  saved: "已保存到服务器",
  error: "保存失败",
};

function answerText(attempt: SubjectiveAttempt) {
  if (attempt.answer.kind === "case") {
    return Object.entries(attempt.answer.responses ?? {}).map(([key, value]) => `${key.toUpperCase()}  ${value}`).join("\n\n");
  }
  return `标题：${attempt.answer.title ?? ""}\n\n摘要：${attempt.answer.abstract ?? ""}\n\n正文：${attempt.answer.body ?? ""}`;
}

function DraftStatus({ state }: { state: DraftState }) {
  return (
    <span className={`draft-status is-${state}`} aria-live="polite">
      {state === "saved" ? <Check size={15} /> : <Save size={15} />}
      {draftLabels[state]}
    </span>
  );
}

export function SubjectivePractice({ subject, catalog }: { subject: SubjectiveSubject; catalog?: SubjectCatalogEntry }) {
  const practice = useSubjectivePractice(subject);
  const progress = practice.items.length ? ((practice.index + 1) / practice.items.length) * 100 : 0;

  const updateCaseResponse = (requirementId: string, value: string) => {
    practice.updateAnswer({
      kind: "case",
      responses: { ...(practice.answer.responses ?? {}), [requirementId]: value },
    });
  };

  const updateEssay = (field: "title" | "abstract" | "body", value: string) => {
    practice.updateAnswer({ ...practice.answer, kind: "essay", [field]: value } as SubjectiveAnswer);
  };

  return (
    <div className="subjective-workspace">
      <div className="subjective-toolbar" aria-label={`${subject}筛选`}>
        <label className="subjective-filter">
          <span>年份</span>
          <select value={practice.year} onChange={(event) => practice.setYear(event.target.value)}>
            <option value="">全部年份</option>
            {(catalog?.years ?? []).map((year) => <option key={year} value={year}>{year}</option>)}
          </select>
        </label>
        <label className="subjective-search">
          <Search size={17} />
          <input value={practice.search} onChange={(event) => practice.setSearch(event.target.value)} placeholder="搜索题目、材料或考点" />
        </label>
        <div className="corpus-count"><strong>{catalog?.publishedCount ?? practice.items.length}</strong> 道可练习</div>
      </div>

      <div className="subjective-grid">
        <main className="main-column">
          <header className="session-head subjective-session-head">
            <div>
              <h1>{subject}训练</h1>
              <p>{practice.current ? `${practice.current.year} ${practice.current.season} · ${practice.current.itemNumber}` : "正在准备题目"}</p>
            </div>
            <div className="session-progress">
              <strong>{practice.items.length ? practice.index + 1 : 0} / {practice.items.length}</strong>
              <div className="progress-track"><div className="progress-fill" style={{ width: `${progress}%` }} /></div>
            </div>
          </header>

          {practice.error && <div className="error-banner" role="alert"><span>{practice.error}</span><button type="button" onClick={() => practice.setError(null)}>关闭</button></div>}
          {practice.loading && <div className="subjective-empty">正在读取题目...</div>}
          {!practice.loading && !practice.current && <div className="subjective-empty">当前筛选下暂无可练习题目</div>}

          {practice.current && (
            <article className="subjective-card">
              <div className="question-eyebrow">
                <span>{practice.current.itemType === "case" ? "CASE STUDY · 案例分析" : "ESSAY · 论文写作"}</span>
                <DraftStatus state={practice.draftState} />
              </div>
              <div className="subjective-title-row">
                <div>
                  <h2>{practice.current.itemType === "case" ? `${practice.current.itemNumber} · ${practice.current.topic}` : practice.current.title}</h2>
                  <p className="source-line">{practice.current.source}</p>
                </div>
                <span className={`verification-badge ${practice.current.verified ? "verified" : "warning"}`}>
                  {practice.current.verified ? "来源已确认" : "回忆整理"}
                </span>
              </div>
              <section className="subjective-prompt">
                <span className="section-label">题目材料</span>
                <p>{practice.current.prompt}</p>
              </section>

              {practice.current.itemType === "case" ? (
                <div className="case-answer-list">
                  {practice.current.requirements.map((requirement) => (
                    <section className="case-answer-block" key={requirement.id}>
                      <div className="requirement-head">
                        <strong>{requirement.label}</strong>
                        {Boolean(requirement.maxScore) && <span>{requirement.maxScore} 分</span>}
                      </div>
                      <p>{requirement.prompt}</p>
                      <textarea
                        aria-label={`${requirement.label}作答`}
                        disabled={Boolean(practice.attempt)}
                        value={practice.answer.responses?.[requirement.id] ?? ""}
                        onChange={(event) => updateCaseResponse(requirement.id, event.target.value)}
                        placeholder="在此写下分析、结论与理由"
                        rows={6}
                      />
                    </section>
                  ))}
                </div>
              ) : (
                <div className="essay-editor">
                  <div className="essay-requirements">
                    <span className="section-label">写作要求</span>
                    {practice.current.requirements.map((requirement) => <p key={requirement.id}><strong>{requirement.id.slice(1)}.</strong> {requirement.prompt}</p>)}
                  </div>
                  <label><span>论文标题</span><input disabled={Boolean(practice.attempt)} value={practice.answer.title ?? ""} onChange={(event) => updateEssay("title", event.target.value)} /></label>
                  <label><span>摘要</span><textarea aria-label="论文摘要" disabled={Boolean(practice.attempt)} value={practice.answer.abstract ?? ""} onChange={(event) => updateEssay("abstract", event.target.value)} rows={6} placeholder="概括项目背景、你的角色、方法和效果" /></label>
                  <label><span>正文</span><textarea aria-label="论文正文" disabled={Boolean(practice.attempt)} value={practice.answer.body ?? ""} onChange={(event) => updateEssay("body", event.target.value)} rows={18} placeholder="按三项写作要求展开，用真实项目细节支撑论点" /></label>
                </div>
              )}

              {practice.attempt && (
                <section className="subjective-review" aria-label="作答对照">
                  <div className="review-heading"><Check size={19} /><div><strong>本次作答已保存</strong><span>对照参考内容后完成自评</span></div></div>
                  {practice.current.itemType === "case" ? practice.current.requirements.map((requirement) => (
                    <div className="reference-block" key={requirement.id}>
                      <strong>{requirement.label}参考答案</strong>
                      <p>{practice.attempt?.referenceAnswer?.responses?.[requirement.id] || "暂无独立参考答案"}</p>
                    </div>
                  )) : (
                    <div className="essay-scoring-points">
                      {practice.attempt.scoringPoints?.map((point, index) => <p key={`${point.requirementId}-${index}`}><strong>{index + 1}</strong>{point.text}</p>)}
                    </div>
                  )}
                  <div className="subjective-rating" aria-label="本次作答自评">
                    {ratingLabels.map((rating) => (
                      <button className={`rating-button ${practice.attempt?.rating === rating.value ? "active" : ""}`} type="button" key={rating.value} disabled={practice.saving} onClick={() => void practice.rate(rating.value)}>
                        <strong>{rating.label}</strong><span>{rating.hint}</span>
                      </button>
                    ))}
                  </div>
                </section>
              )}

              <footer className="subjective-actions">
                <button className="secondary-button" type="button" disabled={practice.index === 0} onClick={() => practice.moveTo(practice.index - 1)}><ChevronLeft size={18} />上一题</button>
                {!practice.attempt && <button className="primary-button" type="button" disabled={practice.saving} onClick={() => void practice.submit()}><Send size={18} />{practice.saving ? "正在提交" : "提交作答"}</button>}
                <button className="secondary-button" type="button" disabled={practice.index >= practice.items.length - 1} onClick={() => practice.moveTo(practice.index + 1)}>下一题<ChevronRight size={18} /></button>
              </footer>
            </article>
          )}
        </main>

        <aside className="right-column subjective-side">
          <section className="side-card answer-map-card">
            <div className="side-card-title"><span>答题卡</span><small>{practice.items.length} 题</small></div>
            <div className="subjective-answer-map">
              {practice.items.map((item, itemIndex) => (
                <button
                  type="button"
                  aria-label={`跳转到第 ${itemIndex + 1} 题`}
                  className={`${itemIndex === practice.index ? "active" : ""} ${practice.answeredIds.has(item.id) ? "answered" : ""}`}
                  key={item.id}
                  onClick={() => practice.moveTo(itemIndex)}
                >{itemIndex + 1}</button>
              ))}
            </div>
          </section>
          <section className="side-card history-card">
            <div className="side-card-title"><span><History size={17} />历史作答</span><small>{practice.history.length} 次</small></div>
            {practice.history.length === 0 ? <p className="history-empty">提交后，每次作答原文会保留在这里</p> : practice.history.map((record) => (
              <details className="history-entry" key={record.id}>
                <summary><span><Clock3 size={15} />{new Date(record.submittedAt).toLocaleString("zh-CN", { hour12: false })}</span><strong>{ratingLabels.find((item) => item.value === record.rating)?.label ?? "未自评"}</strong></summary>
                <pre>{answerText(record)}</pre>
              </details>
            ))}
          </section>
          <section className="side-card corpus-note">
            <FileText size={18} />
            <div><strong>{catalog?.draftCount ?? 0} 道待修复草稿</strong><p>图片缺失、答案未对齐或回忆不完整的题目不进入正式练习。</p></div>
          </section>
        </aside>
      </div>
    </div>
  );
}
