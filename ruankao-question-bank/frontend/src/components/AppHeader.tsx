import { BookOpen, Focus, History, Menu, Moon, Sun } from "lucide-react";
import type { ViewName } from "../types";

interface Props {
  view: ViewName;
  theme: "dark" | "light";
  onNavigate: (view: ViewName) => void;
  onToggleTheme: () => void;
}

export function AppHeader({ view, theme, onNavigate, onToggleTheme }: Props) {
  return (
    <header className="topbar">
      <div className="breadcrumb">
        <button className="icon-btn mobile-menu" type="button" onClick={() => onNavigate(view === "practice" ? "versions" : "practice")} aria-label={view === "practice" ? "查看版本记录" : "返回练习"}>
          <Menu size={18} />
        </button>
        <span>软考高级</span>
        <span className="breadcrumb-separator">/</span>
        <b>{view === "practice" ? "系统架构设计师 · 综合知识" : "版本记录"}</b>
      </div>
      <div className="top-actions">
        {view === "practice" && <span className="focus-chip"><Focus size={14} />专注练习</span>}
        <button className="icon-btn mobile-switch" type="button" onClick={() => onNavigate(view === "practice" ? "versions" : "practice")} title={view === "practice" ? "查看版本记录" : "返回练习"} aria-label={view === "practice" ? "查看版本记录" : "返回练习"}>
          {view === "practice" ? <History size={18} /> : <BookOpen size={18} />}
        </button>
        <button className="icon-btn" type="button" onClick={onToggleTheme} title="切换明暗主题" aria-label="切换明暗主题">
          {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
        </button>
        <span className="avatar" aria-label="个人题库">CAT</span>
      </div>
    </header>
  );
}
