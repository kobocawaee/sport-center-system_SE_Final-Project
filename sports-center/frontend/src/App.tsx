import { useQuery } from "@tanstack/react-query";
import { Link, Route, Routes } from "react-router-dom";
import { api } from "./api/client";
import ClockPanel from "./features/devtools/ClockPanel";
import ChangePasswordPage from "./features/auth/ChangePasswordPage";
import LoginPage from "./features/auth/LoginPage";
import { RequireAuth } from "./features/auth/RequireAuth";
import RegisterPage from "./features/identity/RegisterPage";
import { useAuth } from "./features/auth/AuthProvider";
import { parseApiError } from "./shared/errors";

// 型別與 client 由 OpenAPI 產生（src/api/）
async function fetchHealth() {
  const { data, error, response } = await api.GET("/api/v1/health");
  if (error || !data) throw parseApiError(response.status, error);
  return data;
}

function AccountBar() {
  const { me, logout } = useAuth();
  if (!me) return <p><Link to="/register">註冊</Link>　<Link to="/login">登入</Link></p>;
  return (
    <p>
      已登入：{me.kind === "member" ? "會員" : `員工（${me.role}）`} <Link to="/change-password">改密碼</Link>{" "}
      <button onClick={logout}>登出</button>
    </p>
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
      <AccountBar />
      <ClockPanel />
    </main>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route
        path="/change-password"
        element={
          <RequireAuth>
            <ChangePasswordPage />
          </RequireAuth>
        }
      />
    </Routes>
  );
}
