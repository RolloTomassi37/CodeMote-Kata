import { BookOpen, CalendarDays, Search, Star } from "lucide-react";
import type { Filters, Meta } from "../types";

interface Props {
  filters: Filters;
  meta: Meta;
  authenticated: boolean;
  onRequireAuth: () => void;
  onChange: (filters: Filters) => void;
}

export function FiltersPanel({ filters, meta, authenticated, onRequireAuth, onChange }: Props) {
  const availableYears = new Set(meta.years);
  const latestYear = meta.years.length > 0 ? Math.max(...meta.years) : 0;
  const earliestYear = meta.years.length > 0 ? Math.min(2009, ...meta.years) : 0;
  const yearOptions = latestYear > 0
    ? Array.from({ length: latestYear - earliestYear + 1 }, (_, index) => latestYear - index)
    : [];
  const update = <K extends keyof Filters>(key: K, value: Filters[K]) => onChange({ ...filters, [key]: value });
  const updateFavoriteOnly = (checked: boolean) => {
    if (checked && !authenticated) {
      onRequireAuth();
      return;
    }
    update("favoriteOnly", checked);
  };
  return (
    <section className="filter-toolbar" aria-label="题库筛选">
      <div className="filter-fields">
        <label className="compact-field">
          <CalendarDays size={16} />
          <span className="sr-only">考试年份</span>
          <select aria-label="考试年份" value={filters.year} onChange={(event) => update("year", event.target.value)}>
            <option value="">全部年份</option>
            {yearOptions.map((year) => (
              <option key={year} value={year} disabled={!availableYears.has(year)}>
                {availableYears.has(year) ? year : `${year}（资料待恢复）`}
              </option>
            ))}
          </select>
        </label>
        <label className="compact-field">
          <BookOpen size={16} />
          <span className="sr-only">考试科目</span>
          <select aria-label="考试科目" value={filters.subject} onChange={(event) => update("subject", event.target.value)}>
            <option value="">全部科目</option>
            {meta.subjects.map((subject) => <option key={subject} value={subject}>{subject}</option>)}
          </select>
        </label>
        <label className="toolbar-search">
          <Search size={16} />
          <input type="search" value={filters.search} onChange={(event) => update("search", event.target.value)} placeholder="搜索题干或知识点" aria-label="搜索题目" />
        </label>
      </div>
      <div className="filter-toggles">
        <label className={filters.recallOnly ? "filter-toggle active" : "filter-toggle"}>
          <input type="checkbox" checked={filters.recallOnly} onChange={(event) => update("recallOnly", event.target.checked)} />
          回忆真题
        </label>
        <label className={filters.favoriteOnly ? "filter-toggle active" : "filter-toggle"}>
          <input type="checkbox" checked={filters.favoriteOnly} onChange={(event) => updateFavoriteOnly(event.target.checked)} />
          <Star size={14} />收藏题
        </label>
      </div>
    </section>
  );
}
