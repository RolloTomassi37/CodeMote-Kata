import { LoaderCircle, LogIn, UserPlus, X } from "lucide-react";
import { FormEvent, useEffect, useState } from "react";
import { login, register } from "../lib/api";
import type { User } from "../types";

interface Props {
  open: boolean;
  onClose: () => void;
  onAuthenticated: (user: User) => void;
}

type Mode = "login" | "register";

export function AuthDialog({ open, onClose, onAuthenticated }: Props) {
  const [mode, setMode] = useState<Mode>("login");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    if (!open) return;
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === "Escape" && !submitting) onClose();
    };
    document.addEventListener("keydown", handleKey);
    return () => document.removeEventListener("keydown", handleKey);
  }, [onClose, open, submitting]);

  if (!open) return null;

  const changeMode = (next: Mode) => {
    setMode(next);
    setError(null);
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const response = mode === "login"
        ? await login(username.trim(), password)
        : await register(username.trim(), password);
      setPassword("");
      onAuthenticated(response.user);
    } catch (reason) {
      setError((reason as Error).message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="auth-overlay" role="presentation" onMouseDown={(event) => {
      if (event.target === event.currentTarget && !submitting) onClose();
    }}>
      <section className="auth-dialog" role="dialog" aria-modal="true" aria-labelledby="auth-title">
        <button className="icon-btn auth-close" type="button" onClick={onClose} disabled={submitting} aria-label="关闭账号窗口">
          <X size={17} />
        </button>
        <div className="auth-heading">
          <span className="auth-mark"><img src="/codemote-kata-logo.png" alt="" /></span>
          <div>
            <p>CODEMOTE-KATA</p>
            <h2 id="auth-title">{mode === "login" ? "登录学习账号" : "创建学习账号"}</h2>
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
            <input
              type="password"
              autoComplete={mode === "login" ? "current-password" : "new-password"}
              minLength={8}
              value={password}
              onChange={(event) => setPassword(event.target.value)}
              placeholder="至少 8 个字符"
              required
            />
          </label>
          {error && <div className="auth-error" role="alert">{error}</div>}
          <button className="btn primary auth-submit" type="submit" disabled={submitting}>
            {submitting ? <LoaderCircle className="auth-spinner" size={17} /> : mode === "login" ? <LogIn size={17} /> : <UserPlus size={17} />}
            {submitting ? "正在处理" : mode === "login" ? "登录" : "注册并登录"}
          </button>
        </form>
      </section>
    </div>
  );
}
