import { useEffect, useState } from "react";
import { GitCommitHorizontal } from "lucide-react";
import { getVersions } from "../lib/api";
import type { AppVersion } from "../types";

export function VersionsView() {
  const [versions, setVersions] = useState<AppVersion[]>([]);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => { getVersions().then((response) => setVersions(response.items)).catch((reason: Error) => setError(reason.message)); }, []);
  return (
    <main className="versions-page">
      <header className="versions-header"><p>PRODUCT CHANGELOG</p><h1>版本记录</h1><span>每个可用版本的功能、数据结构与体验变化。</span></header>
      {error && <div className="error-banner" role="alert">{error}</div>}
      <div className="version-list">
        {versions.map((item) => (
          <article className="version-entry" key={item.version}>
            <div className="version-marker"><GitCommitHorizontal size={18} /></div>
            <div className="version-content">
              <div className="version-heading"><div><span>v{item.version}</span><h2>{item.title}</h2></div><time>{new Intl.DateTimeFormat("zh-CN", { dateStyle: "long" }).format(new Date(item.releasedAt))}</time></div>
              <p>{item.description}</p>
              <ul>{item.changes.map((change) => <li key={change}>{change}</li>)}</ul>
            </div>
          </article>
        ))}
      </div>
    </main>
  );
}
