import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Logo } from "../member/MemberShell";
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

// 示範帳號清單：必須與 backend/app/cli/seed.py 的 seed-demo 同步（DEMO_STAFF、DEMO_MEMBER_EMAIL、DEMO_SENIOR_EMAIL）。
// 只放 seed-demo 一定會建立的帳號；flow-c、gym 等獨立 CLI 建立的帳號不放。只帶入帳號，不帶密碼。
// 同步由兩邊測試各自守住：LoginPage.test.tsx（本清單）與 backend test_cli.py（seed 實際建立的帳號）；
// 沒有測試比對這兩邊彼此，所以 seed.py、本檔（含 LoginPage.test.tsx 的 EXPECTED）、test_cli.py 的 LOGIN_PAGE_* 三處要一起改。
const DEMO_ACCOUNTS: { kind: Kind; account: string; label: string }[] = [
  { kind: "staff", account: "demo_front_desk", label: roleLabel("front_desk") },
  { kind: "staff", account: "demo_coach", label: `${roleLabel("coach")}（示範教練）` },
  { kind: "staff", account: "demo_coach_wang", label: `${roleLabel("coach")}（王教練）` },
  { kind: "staff", account: "demo_coach_chen", label: `${roleLabel("coach")}（陳教練）` },
  { kind: "staff", account: "demo_coach_lin", label: `${roleLabel("coach")}（林教練）` },
  { kind: "staff", account: "demo_ops", label: roleLabel("ops_manager") },
  { kind: "staff", account: "demo_admin", label: roleLabel("sys_admin") },
  { kind: "member", account: "demo.member@example.com", label: "一般會員" },
  { kind: "member", account: "demo.senior@example.com", label: "長者會員（身分別折扣）" },
];

const DEMO_GROUPS: { kind: Kind; title: string }[] = [
  { kind: "staff", title: "員工" },
  { kind: "member", title: "會員" },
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

  // 方向鍵／Home／End 同步切換並移焦點；preventDefault 後 Radix 自己的（非同步）處理會略過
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
    <div className="min-h-screen bg-background text-base leading-relaxed text-foreground">
      <main className="mx-auto flex w-full max-w-md flex-col gap-4 px-4 py-6 sm:px-6">
        <Logo />
        <h1 tabIndex={-1} className="m-0 text-display-member">
          登入
        </h1>
        <Card>
          <Tabs value={kind} onValueChange={(v) => selectTab(v as Kind)}>
            <TabsList aria-label="登入身分">
              {TABS.map((t) => (
                <TabsTrigger
                  key={t.kind}
                  value={t.kind}
                  ref={(el) => {
                    tabRefs.current[t.kind] = el;
                  }}
                  onKeyDown={onTabKey}
                >
                  {t.label}
                </TabsTrigger>
              ))}
            </TabsList>
            <TabsContent value={kind} asChild>
              <form className="flex flex-col" onSubmit={submit}>
                <div className="mb-4">
                  <Label htmlFor="login-account" className="mb-1 text-base font-bold">
                    {tab.accountLabel}
                  </Label>
                  <Input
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
                <div className="mb-4">
                  <Label htmlFor="login-password" className="mb-1 text-base font-bold">
                    密碼
                  </Label>
                  <Input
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
                  <p id="login-error" role="alert" className="mb-4 mt-0 text-destructive">
                    <strong>{error}</strong>
                  </p>
                )}
                <Button type="submit" className="w-full" disabled={submitting}>
                  {submitting ? "處理中…" : "登入"}
                </Button>
              </form>
            </TabsContent>
          </Tabs>
          <p className="m-0 text-center text-sm text-muted-foreground">
            還不是會員？
            <Link to="/register" className="text-primary underline">
              註冊
            </Link>
          </p>
        </Card>
        {devTools && (
          <Card className="p-0 member:p-0">
            <details className="px-4 py-3 member:px-6">
              <summary className="min-h-8 cursor-pointer">示範帳號</summary>
              {DEMO_GROUPS.map((g) => (
                <section key={g.kind} aria-labelledby={`demo-${g.kind}`} className="mt-3">
                  <h2 id={`demo-${g.kind}`} className="m-0 text-sm font-bold text-muted-foreground">
                    {g.title}
                  </h2>
                  <ul className="m-0 mt-1 flex list-none flex-col gap-1 p-0">
                    {DEMO_ACCOUNTS.filter((d) => d.kind === g.kind).map((d) => (
                      <li key={d.account}>
                        <button
                          type="button"
                          className="flex min-h-11 w-full cursor-pointer items-center rounded-md border-0 bg-transparent px-2 py-2 text-left text-base text-primary underline outline-none hover:bg-muted focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2"
                          onClick={() => {
                            selectTab(d.kind);
                            setAccounts((a) => ({ ...a, [d.kind]: d.account }));
                            setTimeout(() => document.getElementById("login-password")?.focus(), 0);
                          }}
                        >
                          <span className="break-all">
                            {d.label}：{d.account}
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </details>
          </Card>
        )}
      </main>
    </div>
  );
}
