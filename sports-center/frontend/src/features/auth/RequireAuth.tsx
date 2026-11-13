import type { ReactNode } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";
import { useAuth } from "./AuthProvider";
import { landingPath } from "./landing";
import { can } from "./permissions";

/** 路由守衛：僅改善使用體驗，不是安全邊界（伺服器端另行檢查）。 */
export function RequireAuth({ permission, children }: { permission?: string; children: ReactNode }) {
  const { me, loading } = useAuth();
  const location = useLocation();
  if (loading) return <p>載入中…</p>;
  if (!me) return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  if (permission && !can(me, permission)) {
    return (
      <>
        <p role="alert">您沒有權限檢視此頁面</p>
        <p>
          <Link to={landingPath(me)}>回到首頁</Link>
        </p>
      </>
    );
  }
  return <>{children}</>;
}

/** 依權限隱藏選單項目等元素。 */
export function Can({ permission, children }: { permission: string; children: ReactNode }) {
  const { me } = useAuth();
  return can(me, permission) ? <>{children}</> : null;
}
