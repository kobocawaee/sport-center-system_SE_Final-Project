import { forwardRef } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { statusLabel } from "../../shared/statusLabels";
import { useAuth } from "../auth/AuthProvider";
import { can } from "../auth/permissions";
import SuspensionSummary from "../violations/SuspensionSummary";
import { useMemberSuspension } from "../violations/useViolationSummary";
import type { MemberOut } from "./memberApi";
import MemberReservationsSection from "./MemberReservationsSection";
import MemberTicketsSection from "./MemberTicketsSection";

type Props = { member: MemberOut; onEdit: (m: MemberOut) => void; onReset: (m: MemberOut) => void };

const dateText = (iso: string) => iso.replaceAll("-", "/");

/** 違規點數與停權（Story 7.4）；只在具 `revoke_violation` 時渲染，故無權者不會發請求。載入失敗只影響這一列。 */
function MemberViolationSummary({ memberId }: { memberId: number }) {
  const { data, error, isLoading } = useMemberSuspension(memberId);
  return (
    <div className="border-t border-border px-4 py-3" aria-label="違規點數與停權">
      {data && <SuspensionSummary summary={data} />}
      {isLoading && <p className="m-0 text-sm text-muted-foreground">載入違規點數…</p>}
      {error && <p role="alert" className="m-0 text-sm text-destructive">無法載入違規點數與停權狀態</p>}
    </div>
  );
}

/**
 * 會員查詢結果卡片（`member-lookup-card`）：標題 `h3`（tabindex=-1，操作後的焦點落點）、身分別徽章、「基本資料」。
 * 「編輯」「重設密碼」（`maintain_member`）、「售票」（`sell_ticket`，連到 `/s/tickets` 並預填會員編號）、「代取消預約」展開鈕與預約清單（`cancel_reservation_for_member`，Story 6.2）；「違規撤銷」連結（`revoke_violation`，Story 7.3，連到 `/s/violations` 並帶入會員編號）。
 */
const MemberCard = forwardRef<HTMLHeadingElement, Props>(function MemberCard({ member, onEdit, onReset }, titleRef) {
  const { me } = useAuth();
  const titleId = `member-card-${member.id}`;
  const category = statusLabel("member_category", member.category);
  return (
    <section aria-labelledby={titleId} className="rounded-md border border-border bg-white">
      <div className="flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="flex flex-wrap items-center gap-3">
          <h3 id={titleId} ref={titleRef} tabIndex={-1} className="m-0 text-xl font-bold outline-none">{member.name}</h3>
          <span className="text-xl font-bold">{member.member_no}</span>
          <span className="inline-block rounded-full bg-neutral-tint px-2 py-0.5 text-xs font-bold text-neutral-on-tint">{category}</span>
        </div>
        <div className="flex flex-wrap gap-2">
          {can(me, "maintain_member") && (
            <>
              <Button variant="outline" size="sm" onClick={() => onEdit(member)}>編輯</Button>
              <Button variant="outline" size="sm" onClick={() => onReset(member)}>重設密碼</Button>
            </>
          )}
          {can(me, "sell_ticket") && (
            <Button asChild variant="outline" size="sm">
              <Link to={`/s/tickets?member_no=${encodeURIComponent(member.member_no)}`} aria-label={`售票：${member.name}`}>售票</Link>
            </Button>
          )}
          {can(me, "revoke_violation") && (
            <Button asChild variant="outline" size="sm">
              <Link to={`/s/violations?member_no=${encodeURIComponent(member.member_no)}`} aria-label={`違規撤銷：${member.name}`}>違規撤銷</Link>
            </Button>
          )}
        </div>
      </div>
      {can(me, "revoke_violation") && <MemberViolationSummary memberId={member.id} />}
      <div className="border-t border-border p-4">
        <h4 className="m-0 mb-2 text-sm font-bold">基本資料</h4>
        <dl className="m-0 grid gap-x-6 gap-y-2 sm:grid-cols-2">
          {(
            [
              ["姓名", member.name],
              ["會員編號", member.member_no],
              ["生日", dateText(member.birth_date)],
              ["電話", member.phone],
              ["Email", member.email],
              ["身分別", category],
            ] as const
          ).map(([label, value]) => (
            <div key={label} className="flex gap-3">
              <dt className="w-20 shrink-0 text-muted-foreground">{label}</dt>
              <dd className="m-0 break-all">{value}</dd>
            </div>
          ))}
        </dl>
      </div>
      <MemberTicketsSection
        memberNo={member.member_no}
        canRefund={can(me, "refund_ticket_for_member")}
        onDone={() => setTimeout(() => document.getElementById(titleId)?.focus(), 0)}
      />
      {can(me, "cancel_reservation_for_member") && (
        <MemberReservationsSection
          memberNo={member.member_no}
          memberName={member.name}
          onDone={() => setTimeout(() => document.getElementById(titleId)?.focus(), 0)}
        />
      )}
    </section>
  );
});

export default MemberCard;
