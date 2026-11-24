import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { ApiError, messageForError } from "../../shared/errors";
import { FloorMap } from "../floorMaps/FloorMap";
import { FLOOR_MAPS, matchZone } from "../floorMaps/floorMapData";
import { MapPickButton, scrollMapIntoView } from "../floorMaps/MapPickButton";
import { useWideLayout } from "../floorMaps/useWideLayout";
import { MEMBER_SESSIONS_KEY, listOpenSessions, type SessionOut } from "./courseApi";
import { statusLabel } from "../../shared/statusLabels";
import { sessionRangeLabel } from "./courseRules";
import WaitlistAction from "./WaitlistAction";

/** 付款後回到「我的紀錄／課程報名」（Story 8.9）。 */
export const ENROLL_RETURN_TO = "/m/records?tab=courses";

const money = (n: number) => `NT$ ${n.toLocaleString("zh-TW")}`;
const asError = (e: unknown) => (e instanceof ApiError ? e : new ApiError("INTERNAL_ERROR", 0));

// 課程報名狀態徽章（EXPERIENCE.md 狀態詞表）；候補一律「候補順位 N」，待繳費連到「我的紀錄／課程報名」付款
const ENROLL_VARIANT = { enrolled: "success", pending_payment: "warning", attended: "success", absent: "danger" } as const;

function EnrollStatus({ s }: { s: SessionOut }) {
  const st = s.my_enrollment_status;
  if (!st) return null;
  if (st === "waitlisted") return <div><Badge variant="warning">候補順位 {s.my_waitlist_position}</Badge></div>;
  return (
    <div className="flex flex-wrap items-center gap-2">
      <Badge variant={ENROLL_VARIANT[st]}>{statusLabel("enrollment", st)}</Badge>
      {st === "pending_payment" && <Link to={ENROLL_RETURN_TO} className="underline">前往付款</Link>}
    </div>
  );
}

function SeatBadge({ s }: { s: SessionOut }) {
  const left = s.remaining_seats ?? 0;
  return left > 0 ? <Badge variant="success">剩 {left} 名</Badge> : <Badge variant="warning">額滿</Badge>;
}

/** 會員的課程場次頁 `/m/courses`：未來可報名的場次、剩餘名額與實付金額，報名走模擬付款頁。額滿且開放候補時可加入候補（Story 8.4）。 */
export default function MemberCoursesPage() {
  const h1Ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = "課程場次｜運動中心";
    h1Ref.current?.focus();
  }, []);
  const list = useQuery({ queryKey: MEMBER_SESSIONS_KEY, queryFn: listOpenSessions, retry: false, refetchOnMount: "always" });
  const sessions = list.data ?? [];
  const qc = useQueryClient();
  const [mapSession, setMapSession] = useState<number | null>(null); // 目前在地圖上標示教室的場次
  const mapRef = useRef<HTMLElement>(null);
  const wide = useWideLayout();
  const mapRoom = sessions.find((s) => s.id === mapSession)?.classroom_name;

  return (
    <div className="mx-auto flex w-full max-w-content-member flex-col gap-4">
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-display-member outline-none">課程場次</h1>
      {list.isLoading && <p className="m-0">載入中…</p>}
      {list.error && <p role="alert" className="m-0 text-destructive">{messageForError(asError(list.error))}</p>}
      {list.data && sessions.length === 0 && <p className="m-0 text-muted-foreground">目前沒有開放報名的場次</p>}
      {/* ≥1024px 雙欄：左欄場次卡每列 2 張、右欄 4F 圖 sticky；<1024px 單欄、圖在列表最下方 */}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start">
        {sessions.length > 0 && (
          <ul aria-label="課程場次列表" className="m-0 grid list-none grid-cols-1 gap-3 p-0 lg:grid-cols-2">
            {sessions.map((s) => {
              const when = sessionRangeLabel(s.start_at, s.end_at);
              const full = (s.remaining_seats ?? 0) <= 0;
              return (
                <li key={s.id} className="min-w-0">
                  <Card
                    data-map-marked={mapSession === s.id ? "true" : undefined}
                    className={cn("h-full gap-2 p-4 member:p-6", mapSession === s.id && "border-member-accent ring-2 ring-member-accent")}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h2 className="m-0 text-lg font-bold">{s.course_name}</h2>
                      <SeatBadge s={s} />
                    </div>
                    <p className="m-0 text-sm text-ink-muted">{when}｜{s.classroom_name}｜教練 {s.coach_name}</p>
                    <p className="m-0"><span className="sr-only">您的價格 </span><strong>{money(s.amount_payable ?? 0)}</strong></p>
                    <EnrollStatus s={s} />
                    <div className="mt-auto flex flex-col gap-2 pt-1">
                      <div>
                        <MapPickButton
                          kind="教室"
                          target={`${s.classroom_name}（${s.course_name}）`}
                          pressed={mapSession === s.id}
                          onToggle={() => {
                            const on = mapSession !== s.id;
                            setMapSession(on ? s.id : null);
                            // 單欄時地圖在列表下方：選了且對得到教室才捲過去；雙欄時地圖已在畫面側欄，不捲
                            if (on && !wide && matchZone(FLOOR_MAPS["4F"], s.classroom_name)) scrollMapIntoView(mapRef.current);
                          }}
                        />
                      </div>
                      {!s.already_enrolled && !full && (
                        <div>
                          <Button asChild>
                            <Link
                              to={`/pay?source_type=enrollment&target=${s.id}&return_to=${encodeURIComponent(ENROLL_RETURN_TO)}`}
                              aria-label={`報名 ${s.course_name} ${when}`}
                            >
                              報名
                            </Link>
                          </Button>
                        </div>
                      )}
                      {!s.already_enrolled && full && <WaitlistAction session={s} onJoined={() => void qc.invalidateQueries({ queryKey: MEMBER_SESSIONS_KEY })}
                        onStale={() => void qc.invalidateQueries({ queryKey: MEMBER_SESSIONS_KEY })} />}
                    </div>
                  </Card>
                </li>
              );
            })}
          </ul>
        )}
        <aside className="min-w-0 lg:sticky lg:top-6 lg:col-start-2">
          <FloorMap floor="4F" highlight={mapRoom} sectionRef={mapRef} />
        </aside>
      </div>
    </div>
  );
}
