import { useQuery } from "@tanstack/react-query";
import { Link, Outlet, Route, Routes } from "react-router-dom";
import { api } from "./api/client";
import ClockPanel from "./features/devtools/ClockPanel";
import ChangePasswordPage from "./features/auth/ChangePasswordPage";
import LoginPage from "./features/auth/LoginPage";
import { RequireAuth } from "./features/auth/RequireAuth";
import { ROUTE_PERMISSION } from "./features/auth/routeAccess";
import ProfilePage from "./features/identity/ProfilePage";
import RegisterPage from "./features/identity/RegisterPage";
import { useMemberMe } from "./features/identity/useMemberMe";
import { useAuth } from "./features/auth/AuthProvider";
import CategoryReviewPage from "./features/identity/CategoryReviewPage";
import MemberLookupPage from "./features/members/MemberLookupPage";
import NotificationsPage from "./features/notifications/NotificationsPage";
import StaffAccountsPage from "./features/staff/StaffAccountsPage";
import { StaffShell } from "./features/staff/StaffShell";
import { parseApiError } from "./shared/errors";

// 型別與 client 由 OpenAPI 產生（src/api/）
async function fetchHealth() {
  const { data, error, response } = await api.GET("/api/v1/health");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

export function AccountBar() {
  const { me, logout } = useAuth();
  const { data: member } = useMemberMe(); // 與個人頁共用快取（G-12）
  if (!me) return <p><Link to="/register">註冊</Link>　<Link to="/login">登入</Link></p>;
  if (me.kind !== "member") return null; // 員工走 StaffShell，不經此處
  return (
    <nav className="member-header" aria-label="會員功能">
      <span>{member ? `${member.name}（${member.member_no}）` : "會員"}</span>
      <Link to="/m/profile">我的 QR</Link>
      <Link to="/m/notifications">通知</Link>
      <Link to="/change-password">改密碼</Link>
      <button onClick={logout}>登出</button>
    </nav>
  );
}

/** 共用版型：除 /login、/register 外，每一頁都帶帳號頁首（會員頁首；員工與訪客維持原本的帳號列）。 */
function AppShell() {
  const { me } = useAuth();
  if (me?.kind === "staff") {
    return (
      <StaffShell>
        <Outlet />
      </StaffShell>
    );
  }
  return (
    <>
      <AccountBar />
      <Outlet />
    </>
  );
}

function Home() {
  const { data, error, isLoading } = useQuery({ queryKey: ["health"], queryFn: fetchHealth });
  return (
    <main className="page">
      <h1>運動中心整合管理系統</h1>
      <section className="card">
        <h2>後端狀態</h2>
        {isLoading && <p>檢查中…</p>}
        {error && <p role="alert">無法連線後端</p>}
        {data && (
          <p>
            API：{data.status}／資料庫：{data.db}
          </p>
        )}
      </section>
      <ClockPanel />
    </main>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route element={<AppShell />}>
        <Route path="/" element={<Home />} />
        <Route
          path="/m/profile"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/m/profile"]}>
              <ProfilePage />
            </RequireAuth>
          }
        />
        <Route
          path="/m/notifications"
          element={
            <RequireAuth>
              <NotificationsPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/members"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/members"]}>
              <MemberLookupPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/category-review"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/category-review"]}>
              <CategoryReviewPage />
            </RequireAuth>
          }
        />
        <Route
          path="/s/staff"
          element={
            <RequireAuth permission={ROUTE_PERMISSION["/s/staff"]}>
              <StaffAccountsPage />
            </RequireAuth>
          }
        />
        <Route
          path="/change-password"
          element={
            <RequireAuth>
              <ChangePasswordPage />
            </RequireAuth>
          }
        />
      </Route>
    </Routes>
  );
}
