import { Badge } from "@/components/ui/badge";
import type { SuspensionSummary as Summary } from "./violationsApi";

/** 後端回 `YYYY-MM-DD`；停權結束日一律顯示完整年份 `YYYY/MM/DD`（EXPERIENCE 第 127 行）。 */
export const endDateText = (iso: string) => iso.replaceAll("-", "/");

/**
 * 違規點數與停權狀態（個人頁、會員卡片、/s/violations 共用）。
 * 是否停權完全依後端的 `suspension_end_date`（有值＝停權中），前端不比對日期；沒有停權時不出現任何停權字樣。
 */
export default function SuspensionSummary({ summary, className = "" }: { summary: Summary; className?: string }) {
  const end = summary.suspension_end_date;
  return (
    <div data-testid="suspension-summary" className={`flex flex-wrap items-center gap-x-3 gap-y-1 ${className}`}>
      <span>
        違規點數 <b className="tabular-nums">{summary.violation_points}</b> 點
      </span>
      {end && (
        <>
          <Badge variant="danger">停權中</Badge>
          <span className="font-bold">停權至 {endDateText(end)}</span>
        </>
      )}
    </div>
  );
}
