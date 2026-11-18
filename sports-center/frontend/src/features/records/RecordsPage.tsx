import { useEffect, useRef } from "react";
import { useSearchParams } from "react-router-dom";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { useAuth } from "../auth/AuthProvider";
import { can } from "../auth/permissions";
import { RECORD_TABS } from "./recordTabs";

/** 我的紀錄（/m/records）：單頁多分頁，分頁由 `?tab=` 同步；分頁清單見 recordTabs.ts。 */
export default function RecordsPage() {
  const { me } = useAuth();
  const [params, setParams] = useSearchParams();
  const h1 = useRef<HTMLHeadingElement>(null);
  const tabs = RECORD_TABS.filter((t) => can(me, t.permission));
  const active = tabs.find((t) => t.value === params.get("tab"))?.value ?? tabs[0]?.value;

  useEffect(() => {
    document.title = "我的紀錄｜運動中心";
    h1.current?.focus(); // 換頁後焦點移到 h1（EXPERIENCE.md）
  }, []);

  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4">
      <h1 ref={h1} tabIndex={-1} className="m-0 text-display-member outline-none">
        我的紀錄
      </h1>
      {!active ? (
        <p className="m-0 text-muted-foreground">目前沒有可檢視的紀錄</p>
      ) : (
        <Tabs value={active} onValueChange={(v) => setParams({ tab: v }, { replace: true })}>
          <TabsList aria-label="我的紀錄分頁">
            {tabs.map((t) => (
              <TabsTrigger key={t.value} value={t.value}>
                {t.label}
              </TabsTrigger>
            ))}
          </TabsList>
          {tabs.map((t) => (
            <TabsContent key={t.value} value={t.value}>
              <t.Component />
            </TabsContent>
          ))}
        </Tabs>
      )}
    </div>
  );
}
