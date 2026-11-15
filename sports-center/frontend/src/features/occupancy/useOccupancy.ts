import { useQuery } from "@tanstack/react-query";
import { fetchOccupancy } from "./occupancyApi";

export const OCCUPANCY_POLL_MS = 5000;
export const OCCUPANCY_KEY = ["occupancy"] as const;

/** 即時在場人數：每 5 秒輪詢；失敗時 `data` 保留最後一次成功的值，`isError` 為 true。頁首、首頁、播報區共用同一份快取。 */
export function useOccupancy() {
  return useQuery({
    queryKey: OCCUPANCY_KEY,
    queryFn: fetchOccupancy,
    refetchInterval: OCCUPANCY_POLL_MS,
    retry: false,
  });
}

export const isFull = (v: { current: number; capacity: number }) => v.current >= v.capacity;
