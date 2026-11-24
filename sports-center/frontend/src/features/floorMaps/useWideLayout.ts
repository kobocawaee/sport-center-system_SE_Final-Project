import { useSyncExternalStore } from "react";

/** 雙欄斷點（Tailwind lg，1024px）：與 VenueBookingPage 的雙欄一致。 */
const WIDE_QUERY = "(min-width: 1024px)";

function subscribe(onChange: () => void) {
  if (typeof window.matchMedia !== "function") return () => {};
  const mql = window.matchMedia(WIDE_QUERY);
  // 舊瀏覽器只有 addListener；測試 mock 可能兩者皆無
  if (typeof mql.addEventListener === "function") {
    mql.addEventListener("change", onChange);
    return () => mql.removeEventListener("change", onChange);
  }
  if (typeof mql.addListener === "function") {
    mql.addListener(onChange);
    return () => mql.removeListener(onChange);
  }
  return () => {};
}

const getSnapshot = () => typeof window.matchMedia === "function" && window.matchMedia(WIDE_QUERY).matches;

/** 目前是否為雙欄版面（≥1024px）。無 matchMedia（如 jsdom）視為單欄。 */
export function useWideLayout(): boolean {
  return useSyncExternalStore(subscribe, getSnapshot, () => false);
}
