import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ApiError, messageForError } from "../../shared/errors";
import { useAuth } from "../auth/AuthProvider";
import { Pager, PaymentsTable } from "./PaymentsTable";
import { fetchPayments } from "./paymentsApi";

/** 「我的紀錄」的付款紀錄分頁：只有本人的資料（後端自動限定，不傳 member）。分頁標籤已是「付款紀錄」，內容區不再重複標題。 */
export default function MyPaymentsTab() {
  const { logout } = useAuth();
  const [offset, setOffset] = useState(0);
  const { data, error, isLoading } = useQuery({
    queryKey: ["payments", "me", offset],
    queryFn: () => fetchPayments({}, offset),
    retry: false,
    refetchOnMount: "always",
    placeholderData: keepPreviousData, // 換頁時保留舊資料，避免表格與分頁按鈕卸載而遺失焦點
  });
  const unauthenticated = error instanceof ApiError && error.code === "UNAUTHENTICATED";
  useEffect(() => {
    if (unauthenticated) void logout().catch(() => undefined); // session 失效：登出後由 RequireAuth 導回登入頁
  }, [unauthenticated, logout]);

  return (
    <section className="flex flex-col gap-3">
      {isLoading && <p className="m-0">載入中…</p>}
      {error && !unauthenticated && (
        <p role="alert" className="m-0 text-destructive">
          {messageForError(error as ApiError)}
        </p>
      )}
      {data && data.total === 0 && <p className="m-0 text-muted-foreground">尚無付款紀錄</p>}
      {data && data.total > 0 && (
        <>
          <PaymentsTable data={data} staffView={false} caption="付款紀錄列表" />
          <Pager data={data} onOffset={setOffset} />
        </>
      )}
    </section>
  );
}
