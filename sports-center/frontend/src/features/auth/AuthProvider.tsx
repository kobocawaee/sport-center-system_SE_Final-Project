import { useQuery, useQueryClient, type QueryClient } from "@tanstack/react-query";
import { createContext, useContext, type ReactNode } from "react";
import { api } from "../../api/client";
import { parseApiError } from "../../shared/errors";
import type { Me } from "./permissions";

type AuthState = {
  me: Me | null;
  loading: boolean;
  login: (kind: "member" | "staff", account: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);
const ME_KEY = ["auth", "me"];

// 換人登入或登出時，清掉身分以外的快取。不可用 qc.clear()：它會把 ME_KEY 的 query 一併移除，
// useQuery 的 observer 因而失聯，之後 setQueryData 寫入的新值不會通知畫面更新。
function resetOtherQueries(qc: QueryClient) {
  qc.removeQueries({ predicate: (q) => q.queryKey[0] !== ME_KEY[0] || q.queryKey[1] !== ME_KEY[1] });
}

async function fetchMe(): Promise<Me | null> {
  const { data, error, response } = await api.GET("/api/v1/auth/me");
  const status: number = response.status;
  if (status === 401) return null;
  if (error || !data) throw parseApiError(status, error);
  return data as Me;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const qc = useQueryClient();
  const { data, isLoading } = useQuery({ queryKey: ME_KEY, queryFn: fetchMe, retry: false });

  async function login(kind: "member" | "staff", account: string, password: string) {
    const res =
      kind === "member"
        ? await api.POST("/api/v1/auth/member/login", { body: { email: account, password } })
        : await api.POST("/api/v1/auth/staff/login", { body: { username: account, password } });
    if (res.error || !res.data) throw parseApiError(res.response.status, res.error);
    resetOtherQueries(qc); // 換人登入時不可殘留前一位使用者的快取
    qc.setQueryData(ME_KEY, res.data as Me);
  }

  async function logout() {
    try {
      await api.POST("/api/v1/auth/logout");
    } finally {
      resetOtherQueries(qc);
      qc.setQueryData(ME_KEY, null);
    }
  }

  return (
    <AuthContext.Provider value={{ me: data ?? null, loading: isLoading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth 必須在 AuthProvider 內使用");
  return ctx;
}
