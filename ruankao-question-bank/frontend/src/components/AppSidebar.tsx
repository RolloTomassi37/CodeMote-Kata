import { BarChart3, BookOpen, History, Star } from "lucide-react";
import type { Stats, User, ViewName } from "../types";

interface Props {
  view: ViewName;
  stats: Stats;
  user: User | null;
  onNavigate: (view: ViewName) => void;
}

export function AppSidebar({ view, stats, user, onNavigate }: Props) {
  const accuracy = stats.answered ? `${Math.round(stats.accuracy * 100)}%` : "--";
  return (
    <aside className="workspace-sidebar" aria-label="主导航">
      <button className="sidebar-brand" type="button" onClick={() => onNavigate("practice")}>
        <span className="brand-mark"><img src="/codemote-kata-logo.png" alt="" /></span>
        <span className="brand-name">Codemote-kata</span>
      </button>

      <p className="sidebar-label">学习空间</p>
      <nav className="sidebar-nav">
        <button className={view === "practice" ? "sidebar-nav-item active" : "sidebar-nav-item"} type="button" onClick={() => onNavigate("practice")}>
          <BookOpen size={19} /><span>智能刷题</span>
        </button>
        <button className={view === "versions" ? "sidebar-nav-item active" : "sidebar-nav-item"} type="button" onClick={() => onNavigate("versions")}>
          <History size={19} /><span>版本记录</span>
        </button>
      </nav>

      <p className="sidebar-label">学习记录</p>
      <div className="sidebar-metrics">
        <div><BarChart3 size={18} /><span>累计作答</span><strong>{stats.answered}</strong></div>
        <div><Star size={18} /><span>我的收藏</span><strong>{stats.favorites}</strong></div>
      </div>

      <div className="sidebar-spacer" />
      <section className="study-summary" aria-label="学习概况">
        <div className="study-summary-title">{user ? user.username : "尚未登录"}</div>
        <p>{user ? "收藏已按当前账号独立保存。" : "登录后可保存并同步个人收藏。"}</p>
        <div className="study-summary-stats">
          <span><strong>{stats.correct}</strong>全库答对</span>
          <span><strong>{accuracy}</strong>全库正确率</span>
        </div>
      </section>
    </aside>
  );
}
