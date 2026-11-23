import { useQueries, useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ApiError, messageForError } from "../../shared/errors";
import { FloorMap } from "../floorMaps/FloorMap";
import { FLOOR_MAPS, matchZone } from "../floorMaps/floorMapData";
import { MapPickButton, scrollMapIntoView } from "../floorMaps/MapPickButton";
import { SHOP_TICKETS_KEY, fetchShopPrice, listActiveTicketTypes, shopPriceKey, type TicketTypeOut } from "./ticketShopApi";

/** 付款後回「我的紀錄」的票券與入場分頁，立即看到啟用日、到期日與剩餘次數（UC-19 第 6 步，Story 5.10）。 */
export const TICKET_RETURN_TO = "/m/records?tab=tickets";

const KIND_LABEL: Record<TicketTypeOut["kind"], string> = { single: "單次票", punch_card: "計次卡", monthly: "月票" };
const money = (n: number) => `NT$ ${n.toLocaleString("zh-TW")}`;
const asError = (e: unknown) => (e instanceof ApiError ? e : new ApiError("INTERNAL_ERROR", 0));

function detail(t: TicketTypeOut): string {
  const uses = t.kind === "punch_card" && t.uses ? `${t.uses} 次，` : "";
  return `${KIND_LABEL[t.kind]}｜${t.venue_name}｜${uses}自購買日起 ${t.valid_days} 天內有效`;
}

function Price({ t, amount, error, loading }: { t: TicketTypeOut; amount?: number; error: unknown; loading: boolean }) {
  if (error) return <span role="alert" className="text-destructive">{messageForError(asError(error))}</span>;
  if (loading || amount === undefined) return <span className="text-muted-foreground">計算中…</span>;
  return (
    <span>
      {amount < t.price && (
        <s className="mr-2 text-muted-foreground">
          <span className="sr-only">原價 </span>{money(t.price)}
        </s>
      )}
      <strong><span className="sr-only">您的價格 </span>{money(amount)}</strong>
    </span>
  );
}

/** 會員的票券商店 `/m/tickets`：上架票種與自己的折後價，購買走模擬付款頁。 */
export default function TicketShopPage() {
  const h1Ref = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    document.title = "購買票券｜運動中心";
    h1Ref.current?.focus();
  }, []);
  const list = useQuery({ queryKey: SHOP_TICKETS_KEY, queryFn: listActiveTicketTypes, retry: false, refetchOnMount: "always" });
  const types = list.data ?? [];
  const [mapTicket, setMapTicket] = useState<number | null>(null); // 目前在地圖標示場地的票種
  const map2F = useRef<HTMLElement>(null);
  const mapB1 = useRef<HTMLElement>(null);
  const mapVenue = types.find((t) => t.id === mapTicket)?.venue_name;
  const prices = useQueries({
    queries: types.map((t) => ({ queryKey: shopPriceKey(t.id), queryFn: () => fetchShopPrice(t.id), retry: false, refetchOnMount: "always" as const })),
  });

  return (
    <div className="mx-auto flex w-full max-w-xl flex-col gap-4">
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-display-member outline-none">購買票券</h1>
      {list.isLoading && <p className="m-0">載入中…</p>}
      {list.error && <p role="alert" className="m-0 text-destructive">{messageForError(asError(list.error))}</p>}
      {list.data && types.length === 0 && <p className="m-0 text-muted-foreground">目前沒有上架的票券</p>}
      {types.length > 0 && (
        <ul aria-label="票券列表" className="m-0 flex list-none flex-col gap-3 p-0">
          {types.map((t, i) => (
            <li key={t.id}>
              <Card className="gap-2 p-4 member:p-6">
                <h2 className="m-0 text-lg font-bold">{t.name}</h2>
                <p className="m-0 text-sm text-ink-muted">{detail(t)}</p>
                <p className="m-0"><Price t={t} amount={prices[i]?.data} error={prices[i]?.error} loading={!!prices[i]?.isLoading} /></p>
                <div className="flex flex-wrap gap-2">
                  <MapPickButton
                    kind="場地"
                    target={t.name}
                    pressed={mapTicket === t.id}
                    onToggle={() => {
                      const on = mapTicket !== t.id;
                      setMapTicket(on ? t.id : null);
                      // 兩張圖都在列表下方：捲到有對應場地的那一張（對不到就沒有高亮，不必捲）
                      if (on) scrollMapIntoView(matchZone(FLOOR_MAPS["2F"], t.venue_name) ? map2F.current : matchZone(FLOOR_MAPS["B1"], t.venue_name) ? mapB1.current : null);
                    }}
                  />
                  <Button asChild>
                    <Link
                      to={`/pay?source_type=member_ticket&target=${t.id}&return_to=${encodeURIComponent(TICKET_RETURN_TO)}`}
                      aria-label={`購買 ${t.name}`}
                    >
                      購買
                    </Link>
                  </Button>
                </div>
              </Card>
            </li>
          ))}
        </ul>
      )}
      <FloorMap floor="2F" highlight={mapVenue} sectionRef={map2F} />
      <FloorMap floor="B1" highlight={mapVenue} sectionRef={mapB1} />
    </div>
  );
}
