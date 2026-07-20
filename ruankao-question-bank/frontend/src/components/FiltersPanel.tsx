import { Search } from "lucide-react";
import type { Filters, Meta } from "../types";

interface Props {
  filters: Filters;
  meta: Meta;
  onChange: (filters: Filters) => void;
  mobile?: boolean;
}

export function FiltersPanel({ filters, meta, onChange, mobile = false }: Props) {
  const update = <K extends keyof Filters>(key: K, value: Filters[K]) => onChange({ ...filters, [key]: value });
  if (mobile) {
    return (
      <div className="mobile-filter" aria-label="移动端筛选">
        <select aria-label="考试年份" value={filters.year} onChange={(event) => update("year", event.target.value)}>
          <option value="">全部年份</option>
          {meta.years.map((year) => <option key={year} value={year}>{year}</option>)}
        </select>
        <select aria-label="来源类型" value={filters.recallOnly ? "recall" : "all"} onChange={(event) => update("recallOnly", event.target.value === "recall")}>
          <option value="all">全部真题</option>
          <option value="recall">回忆真题</option>
        </select>
      </div>
    );
  }
  return (
    <aside className="sidebar" aria-label="题库筛选">
      <section className="filter-section">
        <div className="segmented" aria-label="学习模式"><button className="active" type="button">顺序练习</button><button type="button">题库浏览</button></div>
      </section>
      <section className="filter-section">
        <h2 className="filter-title">筛选</h2>
        <label className="field">考试年份
          <select value={filters.year} onChange={(event) => update("year", event.target.value)}>
            <option value="">全部年份</option>
            {meta.years.map((year) => <option key={year} value={year}>{year}</option>)}
          </select>
        </label>
        <label className="field">考试科目
          <select value={filters.subject} onChange={(event) => update("subject", event.target.value)}>
            <option value="">全部科目</option>
            {meta.subjects.map((subject) => <option key={subject} value={subject}>{subject}</option>)}
          </select>
        </label>
        <label className="check-row"><input type="checkbox" checked={filters.recallOnly} onChange={(event) => update("recallOnly", event.target.checked)} />只看回忆真题</label>
        <label className="check-row"><input type="checkbox" checked={filters.favoriteOnly} onChange={(event) => update("favoriteOnly", event.target.checked)} />只看收藏题</label>
      </section>
      <section className="filter-section">
        <h2 className="filter-title">题目搜索</h2>
        <label className="search-field"><Search size={15} /><input type="search" value={filters.search} onChange={(event) => update("search", event.target.value)} placeholder="关键词、知识点" /></label>
      </section>
    </aside>
  );
}
