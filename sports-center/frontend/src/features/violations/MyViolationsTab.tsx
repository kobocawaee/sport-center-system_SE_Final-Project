import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { ApiError, messageForError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import ViolationStatusBadge from "./ViolationStatusBadge";
import { fetchMyViolations, formatDateTime, MY_VIOLATIONS_KEY, REASON_LABELS, SOURCE_LABELS } from "./violationsApi";

/** 「我的紀錄」的違規分頁：本人的違規（含已撤銷），新到舊。 */
export default function MyViolationsTab() {
  const { logout } = useAuth();
  const { data, error, isLoading } = useQuery({
    queryKey: MY_VIOLATIONS_KEY,
    queryFn: fetchMyViolations,
    retry: false,
    refetchOnMount: "always",
  });
  const unauthenticated = error instanceof ApiError && error.code === "UNAUTHENTICATED";
  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined);
  }, [unauthenticated, logout]);

  return (
    <section className="flex flex-col gap-3">
      {isLoading && <p className="m-0">載入中…</p>}
      {error && !unauthenticated && (
        <p role="alert" className="m-0 text-destructive">
          {messageForError(error as ApiError)}
        </p>
      )}
      {data && data.length === 0 && <p className="m-0 text-muted-foreground">沒有違規紀錄</p>}
      {data && data.length > 0 && (
        <ul aria-label="違規紀錄列表" className="m-0 flex list-none flex-col gap-2 p-0">
          {data.map((v) => (
            <li key={v.id} className="flex flex-wrap items-center gap-x-4 gap-y-1 rounded-md border border-border bg-white p-3">
              <b>{REASON_LABELS[v.reason]}</b>
              <span>{SOURCE_LABELS[v.source_type]}</span>
              <span className="tabular-nums text-muted-foreground">{formatDateTime(v.occurred_at)}</span>
              <ViolationStatusBadge v={v} />
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
