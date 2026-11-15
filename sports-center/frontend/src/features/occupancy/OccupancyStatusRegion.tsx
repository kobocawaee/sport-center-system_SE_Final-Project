import { useEffect, useRef, useState } from "react";
import { isFull, useOccupancy } from "./useOccupancy";

/**
 * 殼層常駐的 polite 狀態區（每個殼各放一個）。5 秒輪詢不得整段反覆重讀，
 * 所以只在「某場地變成已滿」「已滿解除」「更新失敗」時寫入一句；首輪載入不播報。
 */
export function OccupancyStatusRegion() {
  const { data, isError, dataUpdatedAt } = useOccupancy();
  const [message, setMessage] = useState("");
  const prevFull = useRef<Set<number> | null>(null);
  const prevFailed = useRef(false);

  useEffect(() => {
    const parts: string[] = [];
    if (data) {
      const full = new Set(data.filter(isFull).map((v) => v.venue_id));
      if (prevFull.current) {
        for (const v of data) {
          const was = prevFull.current.has(v.venue_id);
          if (full.has(v.venue_id) && !was) parts.push(`${v.name}已滿`);
          if (!full.has(v.venue_id) && was) parts.push(`${v.name}已解除已滿`);
        }
      }
      prevFull.current = full;
    }
    if (isError && !prevFailed.current) parts.push("在場人數更新失敗");
    prevFailed.current = isError;
    if (parts.length) setMessage(parts.join("；"));
  }, [data, isError, dataUpdatedAt]);

  return (
    <div role="status" aria-live="polite" className="sr-only">
      {message}
    </div>
  );
}
