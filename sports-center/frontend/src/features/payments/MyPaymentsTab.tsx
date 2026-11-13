import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { ApiError, messageForError } from "../../shared/errors";
import { Pager, PaymentsTable } from "./PaymentsTable";
import { fetchPayments } from "./paymentsApi";

/** 「我的紀錄」的付款紀錄分頁：只有本人的資料（後端自動限定，不傳 member）。 */
export default function MyPaymentsTab() {
  const [offset, setOffset] = useState(0);
  const { data, error, isLoading } = useQuery({
    queryKey: ["payments", "me", offset],
    queryFn: () => fetchPayments({}, offset),
    retry: false,
    refetchOnMount: "always",
  });
  return (
    <section aria-labelledby="my-payments-title" className="flex flex-col gap-3">
      <h2 id="my-payments-title" className="m-0 text-xl font-bold">
        付款紀錄
      </h2>
      {isLoading && <p className="m-0">載入中…</p>}
      {error && (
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
