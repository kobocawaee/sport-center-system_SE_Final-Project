import { useState, type FormEvent } from "react";
import { Navigate, useLocation } from "react-router-dom";
import { ApiError, errorMessage } from "../../shared/errors";
import { useAuth } from "./AuthProvider";

export default function LoginPage() {
  const { me, login } = useAuth();
  const location = useLocation();
  const [kind, setKind] = useState<"member" | "staff">("member");
  const [account, setAccount] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  if (me) return <Navigate to={(location.state as { from?: string } | null)?.from ?? "/"} replace />;

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await login(kind, account, password);
    } catch (err) {
      setError(errorMessage(err instanceof ApiError ? err.code : null));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="page">
      <h1>登入</h1>
      <form className="card" onSubmit={submit}>
        <label>
          身分{" "}
          <select value={kind} onChange={(e) => setKind(e.target.value as "member" | "staff")}>
            <option value="member">會員（Email）</option>
            <option value="staff">員工（帳號）</option>
          </select>
        </label>
        <p>
          <input aria-label="帳號" value={account} onChange={(e) => setAccount(e.target.value)} required />
        </p>
        <p>
          <input
            aria-label="密碼"
            type="password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            required
          />
        </p>
        {error && <p role="alert">{error}</p>}
        <button type="submit" disabled={submitting}>登入</button>
      </form>
    </main>
  );
}
