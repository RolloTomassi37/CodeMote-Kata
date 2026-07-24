import { BookOpen, Focus, History, LogIn, LogOut, Menu, Moon, Sun } from "lucide-react";
import { useState } from "react";
import type { User, ViewName } from "../types";

interface Props {
  view: ViewName;
  theme: "dark" | "light";
  user: User | null;
  authLoading: boolean;
  onNavigate: (view: ViewName) => void;
  onToggleTheme: () => void;
  onOpenAuth: () => void;
  onLogout: () => Promise<void>;
}

export function AppHeader({ view, theme, user, authLoading, onNavigate, onToggleTheme, onOpenAuth, onLogout }: Props) {
  const [accountOpen, setAccountOpen] = useState(false);
  const initials = user?.username.slice(0, 2).toUpperCase() ?? "";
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
        <div className="account-area">
          {user ? (
            <>
              <button className="avatar" type="button" onClick={() => setAccountOpen((value) => !value)} aria-label={`账号 ${user.username}`} aria-expanded={accountOpen}>
                {initials}
              </button>
              {accountOpen && (
                <div className="account-menu">
                  <div><span>当前账号</span><strong>{user.username}</strong></div>
                  <button type="button" onClick={() => {
                    setAccountOpen(false);
                    void onLogout();
                  }}>
                    <LogOut size={16} />退出登录
                  </button>
                </div>
              )}
            </>
          ) : (
            <button className="account-login" type="button" disabled={authLoading} onClick={onOpenAuth}>
              <LogIn size={16} />登录
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
