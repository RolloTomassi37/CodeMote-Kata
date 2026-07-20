import { BookOpen, History, Moon, Sun } from "lucide-react";
import type { Stats, ViewName } from "../types";

interface Props {
  view: ViewName;
  stats: Stats;
  theme: "dark" | "light";
  onNavigate: (view: ViewName) => void;
  onToggleTheme: () => void;
}

export function AppHeader({ view, stats, theme, onNavigate, onToggleTheme }: Props) {
  const accuracy = stats.answered ? `${Math.round(stats.accuracy * 100)}%` : "--";
  return (
    <header className="app-header">
      <button className="brand" type="button" onClick={() => onNavigate("practice")}>
        <strong>系统架构设计师题库</strong>
        <span>SYSTEM ARCHITECT · REACT + GO</span>
      </button>
      <nav className="main-nav" aria-label="主导航">
        <button className={view === "practice" ? "nav-button active" : "nav-button"} type="button" onClick={() => onNavigate("practice")}>
          <BookOpen size={16} />练习
        </button>
        <button className={view === "versions" ? "nav-button active" : "nav-button"} type="button" onClick={() => onNavigate("versions")}>
          <History size={16} />版本记录
        </button>
      </nav>
      <div className="header-tools">
        <button className="icon-button mobile-nav-button" type="button" onClick={() => onNavigate(view === "practice" ? "versions" : "practice")} title={view === "practice" ? "查看版本记录" : "返回练习"} aria-label={view === "practice" ? "查看版本记录" : "返回练习"}>
          {view === "practice" ? <History size={18} /> : <BookOpen size={18} />}
        </button>
        <div className="header-stats" aria-label="学习统计">
          <div className="stat"><strong>{stats.answered}</strong><span>已答</span></div>
          <div className="stat optional"><strong>{accuracy}</strong><span>正确率</span></div>
          <div className="stat optional"><strong>{stats.favorites}</strong><span>收藏</span></div>
        </div>
        <button className="icon-button" type="button" onClick={onToggleTheme} title="切换明暗主题" aria-label="切换明暗主题">
          {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
        </button>
      </div>
    </header>
  );
}
