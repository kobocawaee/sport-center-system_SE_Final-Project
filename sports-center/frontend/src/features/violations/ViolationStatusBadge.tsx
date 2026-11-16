import { Badge } from "@/components/ui/badge";
import type { ViolationOut } from "./violationsApi";

/** 違規狀態：有效／已撤銷（皆 neutral，EXPERIENCE.md 狀態詞彙表）；已撤銷附撤銷原因。 */
export default function ViolationStatusBadge({ v }: { v: Pick<ViolationOut, "revoked" | "revoke_reason"> }) {
  return (
    <span className="inline-flex flex-wrap items-center gap-1.5">
      <Badge variant="neutral">{v.revoked ? "已撤銷" : "有效"}</Badge>
      {v.revoked && v.revoke_reason && <span className="text-sm text-muted-foreground">撤銷原因：{v.revoke_reason}</span>}
    </span>
  );
}
