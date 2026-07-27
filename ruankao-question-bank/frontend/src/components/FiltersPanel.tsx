import { CalendarDays, Layers3, Shuffle, SlidersHorizontal, Sparkles } from "lucide-react";
import type { PracticeCriteria, PracticeMeta, PracticeMode, PracticeSession } from "../types";

interface Props {
  criteria: PracticeCriteria;
  meta: PracticeMeta;
  session: PracticeSession | null;
  saving: boolean;
  onChange: (criteria: PracticeCriteria) => void;
  onGenerate: () => void;
}

const modes: Array<{ value: PracticeMode; label: string; icon: typeof Sparkles }> = [
  { value: "default", label: "默认规则", icon: Sparkles },
  { value: "topic", label: "题型考点", icon: Layers3 },
  { value: "year", label: "按年份", icon: CalendarDays },
  { value: "custom", label: "自定义", icon: SlidersHorizontal },
];

const profiles = [
  { value: "balanced", label: "均衡随机" },
  { value: "unseen", label: "未刷优先" },
  { value: "review", label: "错题强化" },
  { value: "random", label: "纯随机" },
] as const;

export function FiltersPanel({ criteria, meta, session, saving, onChange, onGenerate }: Props) {
  const update = <K extends keyof PracticeCriteria>(key: K, value: PracticeCriteria[K]) =>
    onChange({ ...criteria, [key]: value });
  const requiresYear = criteria.mode === "year" || criteria.mode === "custom";
  const requiresTopic = criteria.mode === "topic" || criteria.mode === "custom";
  const canGenerate = (criteria.mode !== "year" || Boolean(criteria.year)) &&
    (criteria.mode !== "topic" || Boolean(criteria.topic));

  return (
    <section className="practice-builder" aria-label="综合知识组卷条件">
      <div className="practice-mode-tabs" role="tablist" aria-label="组卷模式">
        {modes.map(({ value, label, icon: Icon }) => (
          <button
            className={criteria.mode === value ? "practice-mode active" : "practice-mode"}
            type="button"
            role="tab"
            aria-selected={criteria.mode === value}
            key={value}
            onClick={() => update("mode", value)}
          >
            <Icon size={15} />{label}
          </button>
        ))}
      </div>
      <div className="practice-rule-fields">
        <label className="compact-field">
          <span className="field-caption">抽题策略</span>
          <select aria-label="抽题策略" value={criteria.profile} onChange={(event) => update("profile", event.target.value as PracticeCriteria["profile"])}>
            {profiles.map((profile) => <option key={profile.value} value={profile.value}>{profile.label}</option>)}
          </select>
        </label>
        {requiresYear && (
          <label className="compact-field">
            <span className="field-caption">年份</span>
            <select aria-label="组卷年份" value={criteria.year ?? ""} onChange={(event) => update("year", Number(event.target.value) || undefined)}>
              <option value="">全部年份</option>
              {meta.years.map((year) => <option key={year} value={year}>{year}</option>)}
            </select>
          </label>
        )}
        {requiresTopic && (
          <label className="compact-field topic-field">
            <span className="field-caption">题型/考点</span>
            <select aria-label="题型考点" value={criteria.topic ?? ""} onChange={(event) => update("topic", event.target.value || undefined)}>
              <option value="">全部考点</option>
              {meta.topics.map((topic) => <option key={topic.name} value={topic.name}>{topic.name} · {topic.count}</option>)}
            </select>
          </label>
        )}
        {criteria.mode === "custom" && (
          <>
            <label className={criteria.recallOnly ? "filter-toggle active" : "filter-toggle"}>
              <input type="checkbox" checked={criteria.recallOnly} onChange={(event) => update("recallOnly", event.target.checked)} />
              回忆真题
            </label>
            <label className={criteria.favoriteOnly ? "filter-toggle active" : "filter-toggle"}>
              <input type="checkbox" checked={criteria.favoriteOnly} onChange={(event) => update("favoriteOnly", event.target.checked)} />
              收藏优先
            </label>
          </>
        )}
        <button className="primary-button generate-paper" type="button" disabled={!canGenerate || saving} onClick={onGenerate}>
          <Shuffle size={16} />{saving ? "正在组卷" : `换一套 ${meta.questionCount} 题`}
        </button>
      </div>
      {session && (
        <div className="active-paper-meta">
          <span>试卷 #{session.id}</span>
          <span>{session.questionCount} 题</span>
          <span>种子 {session.randomSeed}</span>
          {session.fallbackCount > 0 && <span>智能补位 {session.fallbackCount}</span>}
        </div>
      )}
    </section>
  );
}
