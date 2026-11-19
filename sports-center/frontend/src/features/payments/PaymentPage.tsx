import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { api } from "../../api/client";
import { ApiError, messageForError, parseApiError, suggestionForError } from "../../shared/errors";
import { MEMBER_SESSIONS_KEY, listOpenSessions } from "../courses/courseApi";
import WaitlistAction from "../courses/WaitlistAction";

const SOURCE_LABEL = { reservation: "場地預約", member_ticket: "票券", enrollment: "課程報名" } as const;
type SourceType = keyof typeof SOURCE_LABEL;

// 付款失敗（結果 failed，非錯誤碼）的建議行，依來源類型（EXPERIENCE.md）
const FAILED_HINT: Record<SourceType, string> = {
  member_ticket: "您可以重新購買。",
  reservation: "預約仍保留，請在繳費期限前再次付款。",
  enrollment: "尚未報名，您可以重新報名。",
};

type Preview = { source_type: string; item_name: string; amount: number };
type Outcome = { result: "paid" | "failed"; payment_id: number | null; amount: number; item_name: string };

/** 只接受站內相對路徑：以 / 開頭，且不是 // 或 /\（避免導到站外）。 */
export function safeReturnTo(value: string | null): string | null {
  if (!value || !value.startsWith("/") || value.startsWith("//") || value.startsWith("/\\")) return null;
  if (/[\u0000-\u001f\u007f]/.test(value)) return null; // 瀏覽器會濾掉 tab／換行，"/\t/x" 會變成 "//x"
  return value;
}

function parseTarget(value: string | null): number | null {
  return value && /^[1-9][0-9]*$/.test(value) && Number.isSafeInteger(Number(value)) ? Number(value) : null;
}

const formatAmount = (n: number) => `NT$ ${n.toLocaleString("zh-TW")}`;

// 非安全來源（如區網 http）沒有 crypto.randomUUID，退回 getRandomValues
function newKey(): string {
  if (typeof crypto.randomUUID === "function") return crypto.randomUUID();
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

/** 網址參數（來源或目標）改變就視為另一次付款：重新掛載以換新 key、清掉舊結果。 */
export default function PaymentPage() {
  const [params] = useSearchParams();
  return <PaymentForm key={`${params.get("source_type")}:${params.get("target")}:${params.get("enrollment_id")}`} />;
}

/** 模擬付款頁（/pay?source_type=&target=&return_to=）：沒有真實金流，兩鈕決定結果。 */
function PaymentForm() {
  const [params] = useSearchParams();
  const rawType = params.get("source_type");
  const sourceType = rawType && rawType in SOURCE_LABEL ? (rawType as SourceType) : null;
  const target = parseTarget(params.get("target"));
  const returnTo = safeReturnTo(params.get("return_to"));
  const enrollmentId = parseTarget(params.get("enrollment_id")); // 遞補後的待繳費報名（Story 8.9）：與 target 二擇一
  const hasEnrollmentParam = params.get("enrollment_id") !== null; // 有帶但格式不合（如 abc）＝資料不完整，不退回 target 路徑
  const valid =
    sourceType !== null &&
    (hasEnrollmentParam ? enrollmentId !== null && sourceType === "enrollment" && target === null && params.get("target") === null : target !== null);
  const idParams = enrollmentId !== null ? { enrollment_id: enrollmentId } : { target: target! };

  // 每次開啟頁面一個 key；同頁再按「付款成功」沿用同一個（失敗不寫列、不佔 key）
  const [idempotencyKey] = useState(newKey);
  const inFlight = useRef(false); // 同步旗標：setState 非同步，連點要靠它擋
  const [submitting, setSubmitting] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  const preview = useQuery({
    queryKey: ["payments", "preview", sourceType, target, enrollmentId],
    enabled: valid,
    retry: false,
    refetchOnMount: "always",
    queryFn: async (): Promise<Preview> => {
      const { data, error: err, response } = await api.GET("/api/v1/payments/preview", {
        params: { query: { source_type: sourceType!, ...idParams } },
      });
      if (err || !data) throw parseApiError(response.status, err);
      return data as Preview;
    },
  });

  async function submit(choice: "success" | "failure") {
    if (inFlight.current || !valid) return;
    inFlight.current = true;
    setSubmitting(true);
    setError(null);
    setOutcome(null);
    try {
      const { data, error: err, response } = await api.POST("/api/v1/payments", {
        params: { header: { "Idempotency-Key": idempotencyKey } },
        body: { source_type: sourceType!, ...idParams, outcome: choice },
      });
      if (err || !data) throw parseApiError(response.status, err);
      setOutcome(data as Outcome);
    } catch (e) {
      setError(e instanceof ApiError ? e : new ApiError("INTERNAL_ERROR", 0));
    } finally {
      inFlight.current = false;
      setSubmitting(false);
    }
  }

  // 報名時名額被搶（預覽或付款回 SESSION_FULL）：找出該場次，給同一個候補詢問，並重新載入名額
  const qc = useQueryClient();
  const seatTaken = sourceType === "enrollment" && enrollmentId === null && (error?.code === "SESSION_FULL" || preview.error instanceof ApiError && preview.error.code === "SESSION_FULL");
  const sessions = useQuery({ queryKey: MEMBER_SESSIONS_KEY, queryFn: listOpenSessions, enabled: seatTaken, retry: false, refetchOnMount: "always" });
  const fullSession = seatTaken ? sessions.data?.find((x) => x.id === target) : undefined;
  const waitlisted = fullSession?.my_waitlist_position != null; // 已加入候補：不再顯示額滿錯誤
  // 「您可以加入候補」建議行只在確實可候補時附上，避免與「不開放候補」說明互相矛盾
  const hint = (e: ApiError) => {
    if (e.code === "PAYMENT_DEADLINE_PASSED" && sourceType === "enrollment") return "名額已釋出，請回課程頁重新報名或加入候補。"; // 課程待繳費逾期（不是「重新預約」）
    return e.code === "SESSION_FULL" && !fullSession?.waitlist_open ? null : suggestionForError(e.code);
  };
  const item = preview.data;
  const previewError = preview.error
    ? preview.error instanceof ApiError
      ? preview.error
      : new ApiError("INTERNAL_ERROR", 0)
    : null;

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-4">
      <h1 tabIndex={-1} className="m-0 text-display-member">
        模擬付款
      </h1>
      {!valid && (
        <p role="alert" className="m-0 text-destructive">
          付款資訊不完整，請從原本的頁面重新進入
        </p>
      )}
      {valid && !outcome && preview.isLoading && <p className="m-0">載入中…</p>}
      {previewError && !outcome && !(seatTaken && waitlisted) && (
        <p role="alert" className="m-0 text-destructive">
          {messageForError(previewError)}
          {hint(previewError) && ` ${hint(previewError)}`}
        </p>
      )}
      {seatTaken && !outcome && fullSession && !fullSession.already_enrolled && (
        <Card className="gap-3 p-4 member:p-6">
          <WaitlistAction
            session={fullSession}
            onJoined={() => {
              void qc.invalidateQueries({ queryKey: MEMBER_SESSIONS_KEY });
              void preview.refetch();
            }}
            onStale={() => void qc.invalidateQueries({ queryKey: MEMBER_SESSIONS_KEY })}
          />
        </Card>
      )}
      {outcome?.result === "paid" ? (
        <Card className="gap-2 p-4 member:p-6">
          <p role="status" className="m-0 font-bold">
            付款成功
          </p>
          <p className="m-0">
            {outcome.item_name}，已付 {formatAmount(outcome.amount)}
          </p>
          {sourceType === "reservation" && <p className="m-0">預約已確認</p>}
          {returnTo && (
            <p className="m-0">
              <Link to={returnTo}>返回</Link>
            </p>
          )}
        </Card>
      ) : (
        valid &&
        item && (
          <Card className="gap-3 p-4 member:p-6">
            <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
              <dt className="text-muted-foreground">來源類型</dt>
              <dd className="m-0">{SOURCE_LABEL[sourceType!]}</dd>
              <dt className="text-muted-foreground">項目</dt>
              <dd className="m-0">{item.item_name}</dd>
              <dt className="text-muted-foreground">實付金額</dt>
              <dd className="m-0 font-bold">{formatAmount(item.amount)}</dd>
            </dl>
            {outcome?.result === "failed" && (
              <p role="alert" className="m-0 text-destructive">
                付款未完成，沒有扣款。{enrollmentId !== null ? "報名仍保留，請在繳費期限前再次付款。" : FAILED_HINT[sourceType!]}
              </p>
            )}
            {error && !(seatTaken && waitlisted) && (
              <p role="alert" className="m-0 text-destructive">
                {messageForError(error)}
                {hint(error) && ` ${hint(error)}`}
              </p>
            )}
            <div className="flex flex-col gap-2 sm:flex-row">
              <Button type="button" disabled={submitting || waitlisted} onClick={() => void submit("success")}>
                {submitting ? "處理中…" : "付款成功"}
              </Button>
              <Button type="button" variant="outline" disabled={submitting || waitlisted} onClick={() => void submit("failure")}>
                {submitting ? "處理中…" : "付款失敗"}
              </Button>
            </div>
          </Card>
        )
      )}
    </div>
  );
}
