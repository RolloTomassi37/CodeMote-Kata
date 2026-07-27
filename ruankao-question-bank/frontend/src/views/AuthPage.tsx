import {
  Eye, EyeOff, LoaderCircle, LockKeyhole, LogIn, Moon, ShieldCheck, Sun, UserPlus,
} from "lucide-react";
import { FormEvent, useState } from "react";
import { login, register } from "../lib/api";
import type { User } from "../types";

type AuthMode = "login" | "register";

interface Props {
  theme: "dark" | "light";
  onToggleTheme: () => void;
  onAuthenticated: (user: User) => void;
}

export function AuthPage({ theme, onToggleTheme, onAuthenticated }: Props) {
  const [mode, setMode] = useState<AuthMode>("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [passwordVisible, setPasswordVisible] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const secureContext = window.isSecureContext;

  const changeMode = (next: AuthMode) => {
    setMode(next);
    setPassword("");
    setConfirmation("");
    setError(null);
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;
    if (mode === "register" && password !== confirmation) {
      setError("两次输入的密码不一致");
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const response = mode === "login"
        ? await login(username.trim(), password)
        : await register(username.trim(), password);
      setPassword("");
      setConfirmation("");
      onAuthenticated(response.user);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-page">
      <header className="auth-page-header">
        <div className="auth-page-brand">
          <span className="auth-mark"><img src="/codemote-kata-logo.png" alt="" /></span>
          <strong>Codemote-kata</strong>
        </div>
        <button className="icon-btn" type="button" onClick={onToggleTheme} title="切换明暗主题" aria-label="切换明暗主题">
          {theme === "dark" ? <Sun size={18} /> : <Moon size={18} />}
        </button>
      </header>

      <main className="auth-page-main">
        <section className="auth-page-intro" aria-labelledby="auth-page-title">
          <p className="auth-page-kicker">SYSTEM ARCHITECT STUDY WORKSPACE</p>
          <h1 id="auth-page-title">系统架构设计师<br />学习工作区</h1>
          <p>题库、作答记录、收藏和学习进度均在登录后按账号加载。</p>
          <div className={secureContext ? "connection-state secure" : "connection-state warning"} role="status">
            {secureContext ? <ShieldCheck size={18} /> : <LockKeyhole size={18} />}
            <span>
              <strong>{secureContext ? "当前连接受保护" : "当前未使用安全连接"}</strong>
              <small>{secureContext ? "浏览器已启用安全上下文" : "公网部署建议启用 HTTPS 后再输入账号密码"}</small>
            </span>
          </div>
        </section>

        <section className="auth-panel" aria-labelledby="auth-form-title">
          <div className="auth-panel-heading">
            <span><LockKeyhole size={18} /></span>
            <div>
              <p>身份验证</p>
              <h2 id="auth-form-title">{mode === "login" ? "登录学习账号" : "创建学习账号"}</h2>
            </div>
          </div>

          <div className="auth-tabs" role="tablist" aria-label="账号操作">
            <button className={mode === "login" ? "active" : ""} type="button" role="tab" aria-selected={mode === "login"} onClick={() => changeMode("login")}>
              <LogIn size={16} />登录
            </button>
            <button className={mode === "register" ? "active" : ""} type="button" role="tab" aria-selected={mode === "register"} onClick={() => changeMode("register")}>
              <UserPlus size={16} />注册
            </button>
          </div>

          <form className="auth-form" onSubmit={(event) => void submit(event)}>
            <label>
              <span>用户名</span>
              <input
                autoFocus
                autoComplete="username"
                minLength={3}
                maxLength={32}
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                placeholder="3-32 个字符"
                required
              />
            </label>
            <label>
              <span>密码</span>
              <span className="password-field">
                <input
                  type={passwordVisible ? "text" : "password"}
                  autoComplete={mode === "login" ? "current-password" : "new-password"}
                  minLength={8}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  placeholder="至少 8 个字符"
                  required
                />
                <button type="button" onClick={() => setPasswordVisible((visible) => !visible)} title={passwordVisible ? "隐藏密码" : "显示密码"} aria-label={passwordVisible ? "隐藏密码" : "显示密码"}>
                  {passwordVisible ? <EyeOff size={17} /> : <Eye size={17} />}
                </button>
              </span>
            </label>
            {mode === "register" && (
              <label>
                <span>确认密码</span>
                <input
                  type={passwordVisible ? "text" : "password"}
                  autoComplete="new-password"
                  minLength={8}
                  value={confirmation}
                  onChange={(event) => setConfirmation(event.target.value)}
                  placeholder="再次输入密码"
                  required
                />
              </label>
            )}
            {error && <div className="auth-error" role="alert">{error}</div>}
            <button className="btn primary auth-submit" type="submit" disabled={submitting}>
              {submitting ? <LoaderCircle className="auth-spinner" size={17} /> : mode === "login" ? <LogIn size={17} /> : <UserPlus size={17} />}
              {submitting ? "正在验证" : mode === "login" ? "登录并进入工作区" : "注册并进入工作区"}
            </button>
          </form>

          <details className="auth-privacy">
            <summary>隐私与数据说明</summary>
            <p>系统保存用户名、学习记录和收藏数据。密码仅以不可逆哈希保存，会话令牌通过 HttpOnly Cookie 传输，不写入页面脚本存储。</p>
          </details>
        </section>
      </main>

      <footer className="auth-page-footer">
        <span>© 2026 Codemote-kata</span>
        <span>仅限授权用户访问</span>
      </footer>
    </div>
  );
}
