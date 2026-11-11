import { useQuery } from "@tanstack/react-query";
import { Route, Routes } from "react-router-dom";

type Health = { status: string; db: string };

// 骨架階段暫以手寫型別；Story 1.3 起改由 OpenAPI 產生（src/api/）
async function fetchHealth(): Promise<Health> {
  const res = await fetch("/api/v1/health");
  if (!res.ok) throw new Error(`health ${res.status}`);
  return res.json();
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
    </main>
  );
}

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Home />} />
    </Routes>
  );
}
