import { useCallback, useEffect, useState } from "react";
import { AppHeader } from "./components/AppHeader";
import { PracticeView } from "./views/PracticeView";
import { VersionsView } from "./views/VersionsView";
import type { Stats, ViewName } from "./types";

const emptyStats: Stats = { answered: 0, correct: 0, accuracy: 0, favorites: 0 };

function viewFromHash(): ViewName { return window.location.hash === "#/versions" ? "versions" : "practice"; }

export default function App() {
  const [view, setView] = useState<ViewName>(viewFromHash);
  const [stats, setStats] = useState<Stats>(emptyStats);
  const [theme, setTheme] = useState<"dark" | "light">(() => localStorage.getItem("ruankao-theme") === "light" ? "light" : "dark");
  useEffect(() => {
    const handleHash = () => setView(viewFromHash());
    window.addEventListener("hashchange", handleHash);
    return () => window.removeEventListener("hashchange", handleHash);
  }, []);
  useEffect(() => { document.documentElement.dataset.theme = theme; localStorage.setItem("ruankao-theme", theme); }, [theme]);
  const navigate = useCallback((next: ViewName) => { window.location.hash = next === "versions" ? "/versions" : "/"; }, []);
  const updateStats = useCallback((next: Stats) => setStats(next), []);
  return (
    <>
      <AppHeader view={view} stats={stats} theme={theme} onNavigate={navigate} onToggleTheme={() => setTheme((value) => value === "dark" ? "light" : "dark")} />
      {view === "practice" ? <PracticeView onStatsChange={updateStats} /> : <VersionsView />}
    </>
  );
}
