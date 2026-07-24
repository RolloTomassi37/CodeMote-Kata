import { useCallback, useEffect, useState } from "react";
import { AuthDialog } from "./components/AuthDialog";
import { AppHeader } from "./components/AppHeader";
import { AppSidebar } from "./components/AppSidebar";
import { getCurrentUser, logout } from "./lib/api";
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
  const [authOpen, setAuthOpen] = useState(false);
  const [theme, setTheme] = useState<"dark" | "light">(() => localStorage.getItem("ruankao-theme") === "dark" ? "dark" : "light");
  useEffect(() => {
    const handleHash = () => setView(viewFromHash());
    window.addEventListener("hashchange", handleHash);
    return () => window.removeEventListener("hashchange", handleHash);
  }, []);
  useEffect(() => {
    getCurrentUser()
      .then(setUser)
      .catch((reason) => console.error("load current user", reason))
      .finally(() => setAuthLoading(false));
  }, []);
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("ruankao-theme", theme); }, [theme]);
  const navigate = useCallback((next: ViewName) => { window.location.hash = next === "versions" ? "/versions" : "/"; }, []);
  const updateStats = useCallback((next: Stats) => setStats(next), []);
  const openAuth = useCallback(() => setAuthOpen(true), []);
  const handleLogout = useCallback(async () => {
    try {
      await logout();
      setUser(null);
    } catch (reason) {
      console.error("logout", reason);
    }
  }, []);
  return (
    <div className="workspace-shell">
      <AppSidebar view={view} stats={stats} user={user} onNavigate={navigate} />
      <div className="workspace-main">
        <AppHeader
          view={view}
          theme={theme}
          user={user}
          authLoading={authLoading}
          onNavigate={navigate}
          onToggleTheme={() => setTheme((value) => value === "dark" ? "light" : "dark")}
          onOpenAuth={openAuth}
          onLogout={handleLogout}
        />
        {view === "practice" ? (
          <PracticeView user={user} onRequireAuth={openAuth} onStatsChange={updateStats} />
        ) : <VersionsView />}
      </div>
      <AuthDialog open={authOpen} onClose={() => setAuthOpen(false)} onAuthenticated={(nextUser) => {
        setUser(nextUser);
        setAuthOpen(false);
      }} />
    </div>
  );
}
