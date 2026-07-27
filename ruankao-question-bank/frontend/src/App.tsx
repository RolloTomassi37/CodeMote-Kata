import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "./components/AppHeader";
import { AppSidebar } from "./components/AppSidebar";
import { getCurrentUser, logout } from "./lib/api";
import { AuthPage } from "./views/AuthPage";
import { PracticeView } from "./views/PracticeView";
import { VersionsView } from "./views/VersionsView";
import type { Stats, User, ViewName } from "./types";

const emptyStats: Stats = { answered: 0, correct: 0, accuracy: 0, favorites: 0 };

function viewFromHash(): ViewName { return window.location.hash === "#/versions" ? "versions" : "practice"; }

export default function App() {
  const [view, setView] = useState<ViewName>(viewFromHash);
  const [stats, setStats] = useState<Stats>(emptyStats);
  const [user, setUser] = useState<User | null>(null);
  const [authLoading, setAuthLoading] = useState(true);
  const [theme, setTheme] = useState<"dark" | "light">(() => localStorage.getItem("ruankao-theme") === "dark" ? "dark" : "light");
  useEffect(() => {
    const handleHash = () => setView(viewFromHash());
    window.addEventListener("hashchange", handleHash);
    return () => window.removeEventListener("hashchange", handleHash);
  }, []);
  useEffect(() => {
    getCurrentUser()
      .then((currentUser) => {
        setUser(currentUser);
        if (!currentUser) window.location.hash = "/login";
        if (currentUser && window.location.hash === "#/login") window.location.hash = "/";
      })
      .catch((reason) => console.error("load current user", reason))
      .finally(() => setAuthLoading(false));
  }, []);
  useEffect(() => {
    const handleUnauthorized = () => {
      setUser(null);
      setStats(emptyStats);
      window.location.hash = "/login";
    };
    window.addEventListener("codemote:unauthorized", handleUnauthorized);
    return () => window.removeEventListener("codemote:unauthorized", handleUnauthorized);
  }, []);
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("ruankao-theme", theme); }, [theme]);
  const navigate = useCallback((next: ViewName) => { window.location.hash = next === "versions" ? "/versions" : "/"; }, []);
  const updateStats = useCallback((next: Stats) => setStats(next), []);
  const showLogin = useCallback(() => {
    setUser(null);
    setStats(emptyStats);
    window.location.hash = "/login";
  }, []);
  const handleLogout = useCallback(async () => {
    try {
      await logout();
    } catch (reason) {
      console.error("logout", reason);
    } finally {
      showLogin();
    }
  }, [showLogin]);
  const toggleTheme = useCallback(() => setTheme((value) => value === "dark" ? "light" : "dark"), []);

  if (authLoading) {
    return (
      <div className="auth-loading-page" role="status">
        <span className="auth-mark"><img src="/codemote-kata-logo.png" alt="" /></span>
        <strong>正在验证会话</strong>
      </div>
    );
  }

  if (!user) {
    return <AuthPage theme={theme} onToggleTheme={toggleTheme} onAuthenticated={(nextUser) => {
      setUser(nextUser);
      window.location.hash = "/";
    }} />;
  }

  return (
    <div className="workspace-shell">
      <AppSidebar view={view} stats={stats} user={user} onNavigate={navigate} />
      <div className="workspace-main">
        <AppHeader
          view={view}
          theme={theme}
          user={user}
          onNavigate={navigate}
          onToggleTheme={toggleTheme}
          onLogout={handleLogout}
        />
        {view === "practice" ? (
          <PracticeView key={user.id} user={user} onRequireAuth={showLogin} onStatsChange={updateStats} />
        ) : <VersionsView />}
      </div>
    </div>
  );
}
