import { OccupancyList, UpdateFailed } from "./OccupancyList";
import { useOccupancy } from "./useOccupancy";

/** 首頁區塊：直接列出全部入場制場地的即時在場人數（不需彈出）。 */
export function OccupancySection() {
  const { data, isError, isLoading } = useOccupancy();
  return (
    <section aria-labelledby="occupancy-heading" className="mb-4 rounded-md border border-border bg-white p-4 [overflow-wrap:anywhere]">
      <h2 id="occupancy-heading" className="mt-0 text-xl font-bold">
        目前在場人數
      </h2>
      {isLoading && <p>載入中…</p>}
      {data && data.length > 0 && <OccupancyList items={data} className="max-w-sm" />}
      {data && data.length === 0 && <p>目前沒有開放的入場制場地</p>}
      {isError && <UpdateFailed />}
    </section>
  );
}
