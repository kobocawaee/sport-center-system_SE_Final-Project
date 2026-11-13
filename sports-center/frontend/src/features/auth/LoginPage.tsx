import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { api } from "../../api/client";
import { ApiError, messageForError } from "../../shared/errors";
import { roleLabel } from "../../shared/roles";
import { useAuth } from "./AuthProvider";
import { landingPath } from "./landing";
import { canEnter } from "./routeAccess";
import { useMemberTheme } from "../member/useMemberTheme";

type Kind = "member" | "staff";

const TABS: { kind: Kind; label: string; accountLabel: string; autoComplete: string }[] = [
  { kind: "member", label: "會員（以 Email）", accountLabel: "Email", autoComplete: "username" },
  { kind: "staff", label: "員工（以員工帳號）", accountLabel: "員工帳號", autoComplete: "username" },
];

// 與 seed-demo 的示範帳號一致（只帶入帳號，不帶密碼）
const DEMO_ACCOUNTS: { kind: Kind; account: string; label: string }[] = [
  { kind: "staff", account: "demo_front_desk", label: roleLabel("front_desk") },
  { kind: "staff", account: "demo_coach", label: roleLabel("coach") },
  { kind: "staff", account: "demo_ops", label: roleLabel("ops_manager") },
  { kind: "staff", account: "demo_admin", label: roleLabel("sys_admin") },
  { kind: "member", account: "demo.member@example.com", label: "會員" },
];

/** 單一登入頁：會員／員工分頁籤，各對應不同端點（登入頁用會員主題）。 */
export default function LoginPage() {
  useMemberTheme();
  const { me, login } = useAuth();
  const location = useLocation();
  const [kind, setKind] = useState<Kind>("member");
  const [accounts, setAccounts] = useState<Record<Kind, string>>({ member: "", staff: "" });
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [devTools, setDevTools] = useState(false);
  const tabRefs = useRef<Record<Kind, HTMLButtonElement | null>>({ member: null, staff: null });
  const accountRef = useRef<HTMLInputElement | null>(null);

  // 以 GET /api/dev/clock 探測 dev tools（僅 2xx 代表已啟用；404、5xx、代理錯誤都不渲染示範帳號）
  useEffect(() => {
    let alive = true;
    void (async () => {
      try {
        const { response } = await api.GET("/api/dev/clock");
        if (alive) setDevTools(response.status >= 200 && response.status < 300);
      } catch {
        if (alive) setDevTools(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  if (me) {
    // 只在新登入者進得去來源頁時才導回去；否則（例如管理員登出後換工作人員登入）導到自己的落地頁
    const from = (location.state as { from?: string } | null)?.from;
    return <Navigate to={from && canEnter(me, from) ? from : landingPath(me)} replace />;
  }

  const tab = TABS.find((t) => t.kind === kind)!;

  function selectTab(next: Kind, focusTab = false) {
    setKind(next);
    setError(null);
    if (focusTab) setTimeout(() => tabRefs.current[next]?.focus(), 0);
  }

  function onTabKey(e: KeyboardEvent<HTMLButtonElement>) {
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight" && e.key !== "Home" && e.key !== "End") return;
    e.preventDefault();
    const i = TABS.findIndex((t) => t.kind === kind);
    const next =
      e.key === "Home" ? 0 : e.key === "End" ? TABS.length - 1 : (i + (e.key === "ArrowRight" ? 1 : -1) + TABS.length) % TABS.length;
    selectTab(TABS[next].kind, true);
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(kind, accounts[kind].trim(), password);
    } catch (err) {
      setError(messageForError(err instanceof ApiError ? err : null));
      // 登入失敗本來就要重輸密碼：清空密碼欄（「不清空已填內容」通則的例外），帳號保留，焦點移到密碼欄
      setPassword("");
      setTimeout(() => document.getElementById("login-password")?.focus(), 0);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="page member-theme auth-page">
      <h1 tabIndex={-1}>登入</h1>
      <div className="card form-card">
        <div role="tablist" aria-label="登入身分" className="login-tabs">
          {TABS.map((t) => (
            <button
              key={t.kind}
              ref={(el) => {
                tabRefs.current[t.kind] = el;
              }}
              type="button"
              role="tab"
              id={`login-tab-${t.kind}`}
              aria-selected={kind === t.kind}
              aria-controls="login-panel"
              tabIndex={kind === t.kind ? 0 : -1}
              className="login-tab"
              onClick={() => selectTab(t.kind)}
              onKeyDown={onTabKey}
            >
              {t.label}
            </button>
          ))}
        </div>
        <form role="tabpanel" id="login-panel" aria-labelledby={`login-tab-${kind}`} onSubmit={submit}>
          <div className="field">
            <label htmlFor="login-account">{tab.accountLabel}</label>
            <input
              id="login-account"
              ref={accountRef}
              type={kind === "member" ? "email" : "text"}
              autoComplete={tab.autoComplete}
              value={accounts[kind]}
              onChange={(e) => setAccounts((a) => ({ ...a, [kind]: e.target.value }))}
              aria-invalid={error ? "true" : undefined}
              aria-describedby={error ? "login-error" : undefined}
              required
            />
          </div>
          <div className="field">
            <label htmlFor="login-password">密碼</label>
            <input
              id="login-password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              aria-invalid={error ? "true" : undefined}
              aria-describedby={error ? "login-error" : undefined}
              required
            />
          </div>
          {error && (
            <p id="login-error" role="alert" className="field-error">
              <strong>{error}</strong>
            </p>
          )}
          <button type="submit" className="btn-member-primary" disabled={submitting}>
            {submitting ? "處理中…" : "登入"}
          </button>
        </form>
        <p className="form-foot">
          還不是會員？<Link to="/register">註冊</Link>
        </p>
      </div>
      {devTools && (
        <details className="card demo-accounts">
          <summary>示範帳號</summary>
          <ul>
            {DEMO_ACCOUNTS.map((d) => (
              <li key={d.account}>
                <button
                  type="button"
                  className="demo-account"
                  onClick={() => {
                    selectTab(d.kind);
                    setAccounts((a) => ({ ...a, [d.kind]: d.account }));
                    setTimeout(() => document.getElementById("login-password")?.focus(), 0);
                  }}
                >
                  {d.label}：{d.account}
                </button>
              </li>
            ))}
          </ul>
        </details>
      )}
    </main>
  );
}
