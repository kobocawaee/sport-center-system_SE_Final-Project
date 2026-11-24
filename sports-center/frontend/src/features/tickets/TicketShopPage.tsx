import { useQueries, useQuery } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { cn } from "@/lib/utils";
import { ApiError, messageForError } from "../../shared/errors";
import { FloorMap } from "../floorMaps/FloorMap";
import { FLOOR_MAPS, matchZone } from "../floorMaps/floorMapData";
import { MapPickButton, scrollMapIntoView } from "../floorMaps/MapPickButton";
import { useWideLayout } from "../floorMaps/useWideLayout";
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

/** 場地名對得到哪一層樓層圖；對不到回 null。 */
function floorOf(venue: string): "2F" | "B1" | null {
  return matchZone(FLOOR_MAPS["2F"], venue) ? "2F" : matchZone(FLOOR_MAPS["B1"], venue) ? "B1" : null;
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
  const wide = useWideLayout();
  const [floor, setFloor] = useState<"2F" | "B1">("2F"); // 雙欄時側欄顯示哪一層
  const mapVenue = types.find((t) => t.id === mapTicket)?.venue_name;
  // 單欄時標示的票不會改 floor；視窗拉寬進入雙欄那一刻，側欄要切到標示場地所在樓層，否則看得見的那張圖沒有高亮
  const [prevWide, setPrevWide] = useState(wide);
  if (wide !== prevWide) {
    setPrevWide(wide);
    const f = wide && mapVenue ? floorOf(mapVenue) : null;
    if (f) setFloor(f);
  }
  const prices = useQueries({
    queries: types.map((t) => ({ queryKey: shopPriceKey(t.id), queryFn: () => fetchShopPrice(t.id), retry: false, refetchOnMount: "always" as const })),
  });

  return (
    <div className="mx-auto flex w-full max-w-content-member flex-col gap-4">
      <h1 ref={h1Ref} tabIndex={-1} className="m-0 text-display-member outline-none">購買票券</h1>
      {list.isLoading && <p className="m-0">載入中…</p>}
      {list.error && <p role="alert" className="m-0 text-destructive">{messageForError(asError(list.error))}</p>}
      {list.data && types.length === 0 && <p className="m-0 text-muted-foreground">目前沒有上架的票券</p>}
      {/* ≥1024px 雙欄：左欄票券卡每列 2 張（≥1200px 3 張）、右欄單張樓層圖＋2F／B1 分頁；<1024px 單欄、兩張圖在列表下方 */}
      <div className="grid grid-cols-[minmax(0,1fr)] gap-6 lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start">
        {types.length > 0 && (
          <ul aria-label="票券列表" className="m-0 grid list-none grid-cols-1 gap-3 p-0 lg:grid-cols-2 min-[75rem]:grid-cols-3">
            {types.map((t, i) => (
              <li key={t.id} className="min-w-0">
                <Card
                  data-map-marked={mapTicket === t.id ? "true" : undefined}
                  className={cn("h-full gap-2 p-4 member:p-6", mapTicket === t.id && "border-member-accent ring-2 ring-member-accent")}
                >
                  <h2 className="m-0 text-lg font-bold">{t.name}</h2>
                  <p className="m-0 text-sm text-ink-muted">{detail(t)}</p>
                  <p className="m-0"><Price t={t} amount={prices[i]?.data} error={prices[i]?.error} loading={!!prices[i]?.isLoading} /></p>
                  <div className="mt-auto flex flex-wrap gap-2 pt-1">
                    <MapPickButton
                      kind="場地"
                      target={t.name}
                      pressed={mapTicket === t.id}
                      onToggle={() => {
                        const on = mapTicket !== t.id;
                        setMapTicket(on ? t.id : null);
                        if (!on) return;
                        const f = floorOf(t.venue_name);
                        if (!f) return; // 對不到樓層：只切換按下狀態，不改樓層、不捲動
                        if (wide) setFloor(f); // 雙欄：側欄自動切到該層，圖已在畫面上不捲
                        else scrollMapIntoView(f === "2F" ? map2F.current : mapB1.current); // 單欄：兩張圖在列表下方，捲到那一張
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
        <aside className="flex min-w-0 flex-col gap-4 lg:sticky lg:top-6 lg:col-start-2">
          {wide ? (
            <Tabs value={floor} onValueChange={(v) => setFloor(v as "2F" | "B1")}>
              <TabsList aria-label="選擇樓層">
                <TabsTrigger value="2F">2F 健身房</TabsTrigger>
                <TabsTrigger value="B1">B1 泳池</TabsTrigger>
              </TabsList>
              <TabsContent value="2F"><FloorMap floor="2F" highlight={mapVenue} /></TabsContent>
              <TabsContent value="B1"><FloorMap floor="B1" highlight={mapVenue} /></TabsContent>
            </Tabs>
          ) : (
            <>
              <FloorMap floor="2F" highlight={mapVenue} sectionRef={map2F} />
              <FloorMap floor="B1" highlight={mapVenue} sectionRef={mapB1} />
            </>
          )}
        </aside>
      </div>
    </div>
  );
}
