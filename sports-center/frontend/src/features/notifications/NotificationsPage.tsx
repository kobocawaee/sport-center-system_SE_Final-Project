import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { Link } from "react-router-dom";
import { Card } from "@/components/ui/card";
import { api } from "../../api/client";
import { ApiError, messageForError, parseApiError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { notificationLink } from "./notificationTargets";

export type NotificationItem = { id: number; event_type: string; content: string; created_at: string };

export const NOTIFICATIONS_KEY = ["notifications", "me"] as const;

async function fetchNotifications(): Promise<NotificationItem[]> {
  const { data, error, response } = await api.GET("/api/v1/notifications/me");
  if (error || !data) throw parseApiError(response.status, error);
  return data as NotificationItem[];
}

function formatTime(iso: string): string {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat("zh-TW", {
    timeZone: "Asia/Taipei", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).format(d);
}

/** 通知頁（/m/notifications）：依時間新到舊；無未讀徽章、無已讀欄位。 */
export default function NotificationsPage() {
  const { me, loading, logout } = useAuth();
  const isMember = me?.kind === "member";
  const { data, error, isLoading } = useQuery({
    queryKey: NOTIFICATIONS_KEY,
    queryFn: fetchNotifications,
    enabled: isMember,
    retry: false,
    refetchOnMount: "always", // 每次進頁都取最新（通知不在別處快取）
  });
  const unauthenticated = error instanceof ApiError && error.code === "UNAUTHENTICATED";

  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined); // session 失效：清身分，RequireAuth 導回 /login
  }, [unauthenticated, logout]);

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-4">
      <h1 tabIndex={-1} className="m-0 text-display-member">
        通知
      </h1>
      {!loading && !isMember && (
        <p role="alert" className="m-0 text-destructive">
          您沒有權限檢視此頁面
        </p>
      )}
      {isMember && isLoading && <p className="m-0">載入中…</p>}
      {error && !unauthenticated && (
        <p role="alert" className="m-0 text-destructive">
          {messageForError(error as ApiError)}
        </p>
      )}
      {data && data.length === 0 && <p className="m-0 text-muted-foreground">沒有通知</p>}
      {data && data.length > 0 && (
        <ul className="m-0 flex list-none flex-col gap-2 p-0">
          {data.map((n) => {
            const to = notificationLink(n.event_type); // 目標頁未建立或未知事件：null → 純文字
            const body = (
              <>
                <span className="notification-content">{n.content}</span>
                <time dateTime={n.created_at} className="mt-1 block text-sm text-muted-foreground">
                  {" "}
                  {formatTime(n.created_at)}
                </time>
              </>
            );
            return (
              <li key={n.id}>
                <Card className="gap-0 p-3 member:p-4">
                  {to ? (
                    <Link to={to} className="block rounded-md text-inherit no-underline outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2">
                      {body}
                    </Link>
                  ) : (
                    body
                  )}
                </Card>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
