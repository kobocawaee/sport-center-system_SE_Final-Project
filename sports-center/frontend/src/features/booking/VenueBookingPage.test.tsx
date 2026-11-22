// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import VenueBookingPage from "./VenueBookingPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const venue = (id: number, name: string, venue_type = "羽球場", open_time = "08:00", close_time = "22:00") => ({
  id, name, venue_type, usage_mode: "reservation", capacity: 4, open_time, close_time, status: "open", created_at: "2026-11-13T10:00:00+08:00",
});
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details: unknown = {}) => res(status, undefined, { error: { code, message: "x", details } });

type Status = "available" | "booked" | "closed" | "ended";
type Venue = ReturnType<typeof venue>;
const p2 = (n: number) => String(n).padStart(2, "0");

function slotsBody(v: Venue, date: string, status: (h: number) => Status, extra: Partial<{ booked_hours: number; cap_hours: number }> = {}) {
  const slots = Array.from({ length: 24 }, (_, h) => {
    const s = status(h);
    return { start_at: `${date}T${p2(h)}:00:00+08:00`, end_at: `${date}T${p2((h + 1) % 24)}:00:00+08:00`, status: s, amount: s === "available" ? 200 : null };
  });
  return { use_date: date, today: "2026-11-05", window_days: 14, venue: v, slots, booked_hours: 0, cap_hours: 2, server_now: sysNow, payment_deadline_hours: 24, ...extra };
}
const openHours = (h: number): Status => (h >= 8 && h < 22 ? "available" : "closed");

const A = venue(1, "羽球場A");
const B = venue(2, "羽球場B");
const T = venue(3, "桌球室", "桌球室");

let sysNow = "2026-11-05T10:00:00+08:00"; // 模擬系統時間（slots 回應的 server_now）；測試內改它再重新查詢＝時鐘面板快轉

function setup(opts: { venues?: Venue[]; slots?: (venueId: number, date: string) => unknown; browserNow?: string } = {}) {
  // 只假造 Date：瀏覽器的今天與伺服器（slotsBody 的 today）一致，避免日期選擇器起點改變而重查
  vi.useFakeTimers({ toFake: ["Date"] });
  vi.setSystemTime(new Date(opts.browserNow ?? "2026-11-05T10:00:00+08:00"));
  const venues = opts.venues ?? [A, B, T];
  const slots = opts.slots ?? ((id: number, date: string) => res(200, slotsBody(venues.find((v) => v.id === id)!, date, openHours)));
  vi.mocked(api.GET).mockImplementation((async (path: string, init?: { params?: { path?: { venue_id: number }; query?: { use_date: string } } }) => {
    if (path === "/api/v1/venues") return res(200, venues);
    if (path === "/api/v1/venues/{venue_id}/slots") return slots(init!.params!.path!.venue_id, init!.params!.query!.use_date);
    return res(404);
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <VenueBookingPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return qc;
}

const cell = (name: RegExp | string) => screen.getByRole("gridcell", { name });
const press = (el: HTMLElement, key: string) => fireEvent.keyDown(el, { key });
const slotCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/venues/{venue_id}/slots");
const NOT_CONTIGUOUS = "一次只能預約連續時段，請先送出這段，再預約下一段";

afterEach(() => {
  sysNow = "2026-11-05T10:00:00+08:00";
  vi.useRealTimers();
  cleanup();
  vi.resetAllMocks();
});

describe("VenueBookingPage 樓層圖", () => {
  const zoneOn = () => [...document.querySelectorAll("[data-highlighted]")].map((g) => g.getAttribute("data-zone"));

  it("顯示 3F 地圖；沒選時段不高亮，選了羽球場A／B 或桌球室的時段後高亮對應場地", async () => {
    setup();
    await screen.findByRole("grid");
    expect(screen.getByRole("img", { name: /^3F 樓層示意圖/ })).toBeTruthy();
    expect(zoneOn()).toEqual([]);
    press(cell(/羽球場A，11\/05 12:00–13:00，可預約/), " ");
    expect(zoneOn()).toEqual(["羽球場A"]);
    press(cell(/羽球場B，11\/05 12:00–13:00，可預約/), " ");
    expect(zoneOn()).toEqual(["羽球場B"]);
    const tabs = screen.getAllByRole("tab");
    fireEvent.mouseDown(tabs[1]);
    fireEvent.click(tabs[1]);
    await waitFor(() => expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["", "桌球室"]));
    expect(zoneOn()).toEqual([]);
    press(cell(/桌球室，11\/05 12:00–13:00，可預約/), " ");
    expect(zoneOn()).toEqual(["桌球室"]);
  });

  it("場地名稱對不到地圖時不高亮、不報錯；地圖在預約摘要與時段格之後，不擋住操作", async () => {
    setup({ venues: [venue(9, "新球場")] });
    await screen.findByRole("grid");
    press(cell(/新球場，11\/05 12:00–13:00，可預約/), " ");
    expect(zoneOn()).toEqual([]);
    const aside = screen.getByRole("complementary", { name: "預約摘要" });
    const map = screen.getByRole("region", { name: "3F 樓層圖" });
    expect(aside.compareDocumentPosition(map) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getByRole("grid").compareDocumentPosition(map) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
});

describe("VenueBookingPage", () => {
  it("手機版不被撐寬：外層單欄用 minmax(0,1fr)、時段格自己橫向捲動", async () => {
    setup();
    const grid = await screen.findByRole("grid");
    expect(grid.className).toContain("overflow-x-auto");
    expect(grid.closest("section")!.parentElement!.className).toContain("grid-cols-[minmax(0,1fr)]");
  });

  it("日期選擇器：伺服器今天起共 15 顆可選、其後為停用；窗口文案取自伺服器", async () => {
    setup();
    const group = await screen.findByRole("group", { name: "選擇使用日" });
    const buttons = within(group).getAllByRole("button") as HTMLButtonElement[];
    expect(buttons.filter((b) => !b.disabled)).toHaveLength(15);
    expect(buttons.filter((b) => b.disabled).length).toBeGreaterThan(0);
    expect(buttons[0].textContent).toContain("11/05（四）");
    expect(buttons[0].textContent).toContain("今天");
    expect(buttons[14].textContent).toContain("11/19");
    expect(buttons[15].getAttribute("aria-describedby")).toBe("win-hint");
    expect(screen.getByText("僅開放今天至第 14 天的使用日（共 15 個使用日）。")).toBeTruthy();
  });

  it("場地類型分頁：預設第一個類型、tablist 有螢幕閱讀器名稱；換類型清掉選取", async () => {
    setup();
    expect(await screen.findByRole("tablist", { name: "選擇場地類型" })).toBeTruthy();
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual(["羽球場", "桌球室"]);
    expect(tabs[0].getAttribute("aria-selected")).toBe("true");
    await screen.findByRole("grid");
    expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["", "羽球場A", "羽球場B"]);
    press(cell(/羽球場A，11\/05 12:00–13:00，可預約/), " ");
    expect(screen.getByText("NT$ 200", { selector: "dd" })).toBeTruthy();
    fireEvent.mouseDown(tabs[1]);
    fireEvent.click(tabs[1]);
    await waitFor(() => expect(screen.getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["", "桌球室"]));
    expect(screen.getByText(/還沒選時段/)).toBeTruthy();
  });

  it("列範圍取所有場地開放時間的聯集；場地自己開放時間外顯示未開放", async () => {
    const wide = venue(2, "羽球場B", "羽球場", "06:00", "23:00");
    setup({
      venues: [A, wide],
      slots: (id, date) => res(200, slotsBody(id === 1 ? A : wide, date, id === 1 ? openHours : (h) => (h >= 6 && h < 23 ? "available" : "closed"))),
    });
    await screen.findByRole("grid");
    const rowHeaders = screen.getAllByRole("rowheader").map((h) => h.textContent);
    expect(rowHeaders[0]).toBe("06:00");
    expect(rowHeaders.at(-1)).toBe("22:00");
    expect(rowHeaders).toHaveLength(17);
    expect(cell("羽球場A，11/05 06:00–07:00，未開放").getAttribute("aria-disabled")).toBe("true");
  });

  it("鍵盤：單一 Tab 停點、方向鍵移動、Space 選取並延伸；選取後焦點留在原格", async () => {
    setup();
    await screen.findByRole("grid");
    const cells = screen.getAllByRole("gridcell");
    expect(cells.filter((c) => c.getAttribute("tabindex") === "0")).toHaveLength(1);
    const first = cell("羽球場A，11/05 11:00–12:00，可預約，NT$ 200");
    first.focus();
    press(first, " ");
    const selected = cell("羽球場A，11/05 11:00–12:00，已選取，NT$ 200");
    expect(selected.textContent).toBe("已選 NT$ 200");
    expect(document.activeElement).toBe(selected);
    press(selected, "ArrowDown");
    const next = cell("羽球場A，11/05 12:00–13:00，可預約，NT$ 200");
    expect(document.activeElement).toBe(next);
    press(next, "Enter");
    expect(screen.getByText("11/05（四）11:00–13:00（2 小時）")).toBeTruthy();
    expect(screen.getByText("NT$ 400", { selector: "dd" })).toBeTruthy();
  });

  it("不可預約的格（未開放、已預約）帶 aria-disabled，Space／Enter 沒有動作", async () => {
    setup({ slots: (id, date) => res(200, slotsBody(id === 1 ? A : B, date, (h) => (h === 12 ? "booked" : h === 13 ? "closed" : openHours(h)))) });
    await screen.findByRole("grid");
    const booked = cell("羽球場A，11/05 12:00–13:00，已預約");
    const closed = cell("羽球場A，11/05 13:00–14:00，未開放");
    for (const c of [booked, closed]) {
      expect(c.getAttribute("aria-disabled")).toBe("true");
      press(c, " ");
      press(c, "Enter");
    }
    expect(screen.getByText(/還沒選時段/)).toBeTruthy();
    expect(screen.getAllByRole("rowheader")[0].textContent).toBe("08:00"); // 列範圍只畫開放時間
  });

  it("已結束的格顯示「已結束」、與未開放不同樣式、不可點，圖例有「已結束」", async () => {
    setup({ slots: (id, date) => res(200, slotsBody(id === 1 ? A : B, date, (h) => (h < 10 && h >= 8 ? "ended" : h === 22 ? "closed" : openHours(h)))) });
    await screen.findByRole("grid");
    const ended = cell("羽球場A，11/05 08:00–09:00，已結束");
    expect(ended.textContent).toBe("已結束");
    expect(ended.getAttribute("aria-disabled")).toBe("true");
    expect(ended.className).not.toContain("border-dashed"); // 未開放才是虛線框
    expect(ended.className).toContain("bg-neutral-tint");
    press(ended, " ");
    press(ended, "Enter");
    fireEvent.click(ended);
    expect(screen.getByText(/還沒選時段/)).toBeTruthy();
    expect(screen.getByText("已結束", { selector: "li" })).toBeTruthy(); // 圖例
    expect(screen.queryByRole("gridcell", { name: /08:00–09:00，未開放/ })).toBeNull();
  });

  it("同場地不相連：選取不變並顯示提示；中間格不動作並提示只能從兩端取消", async () => {
    setup();
    await screen.findByRole("grid");
    press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
    press(cell(/羽球場A，11\/05 16:00–17:00/), " ");
    expect(screen.getByText(NOT_CONTIGUOUS)).toBeTruthy();
    expect(cell(/羽球場A，11\/05 12:00–13:00，已選取/)).toBeTruthy();
    expect(cell(/羽球場A，11\/05 16:00–17:00，可預約/)).toBeTruthy();
    press(cell(/羽球場A，11\/05 13:00–14:00/), " ");
    press(cell(/羽球場A，11\/05 11:00–12:00/), " ");
    press(cell(/羽球場A，11\/05 12:00–13:00/), " "); // 中間格
    expect(screen.getByText("只能從兩端取消已選格，以維持連續")).toBeTruthy();
    expect(screen.queryByText(NOT_CONTIGUOUS)).toBeNull();
    press(cell(/羽球場A，11\/05 11:00–12:00，已選取/), " "); // 兩端可取消
    expect(cell(/羽球場A，11\/05 11:00–12:00，可預約/)).toBeTruthy();
  });

  describe("「已改選」Toast（Radix Toast：約 6 秒消失、滑鼠移入暫停、容器常駐）", () => {
    async function switchVenue() {
      setup();
      await screen.findByRole("grid");
      // 只在這裡才假造計時器，讓 Radix 的 6 秒計時可控；Date 維持與伺服器同一天
      vi.useFakeTimers({ toFake: ["Date", "setTimeout", "clearTimeout"] });
      vi.setSystemTime(new Date("2026-11-05T10:00:00+08:00"));
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      press(cell(/羽球場B，11\/05 15:00–16:00/), " ");
    }

    it("容器一開始就在 DOM，尚未改選時沒有提示", async () => {
      setup();
      await screen.findByRole("grid");
      expect(screen.getByRole("region", { name: /通知/ })).toBeTruthy();
      expect(screen.queryByText("已改選 羽球場B")).toBeNull();
    });

    it("約 6 秒後消失", async () => {
      await switchVenue();
      // 資訊型以 polite 播報（Radix type="background"）；foreground 會變成 assertive
      await act(async () => {
        await new Promise((r) => requestAnimationFrame(() => requestAnimationFrame(() => r(null)))); // Radix 於下一個畫面才送出播報
      });
      const live = Array.from(document.querySelectorAll('[role="status"]')).filter(
        (e) => e.getAttribute("aria-live") !== "off" && e.textContent?.includes("已改選 羽球場B"),
      );
      expect(live).toHaveLength(1);
      expect(live[0].getAttribute("aria-live")).toBe("polite");
      expect(screen.getByText("已改選 羽球場B")).toBeTruthy();
      act(() => void vi.advanceTimersByTime(5000));
      expect(screen.getByText("已改選 羽球場B")).toBeTruthy();
      act(() => void vi.advanceTimersByTime(1500));
      expect(screen.queryByText("已改選 羽球場B")).toBeNull();
      expect(screen.getByRole("region", { name: /通知/ })).toBeTruthy(); // 容器仍在
    });

    it("滑鼠移入暫停計時，移出後繼續", async () => {
      await switchVenue();
      const viewport = screen.getByRole("region", { name: /通知/ });
      act(() => void vi.advanceTimersByTime(4000));
      fireEvent.pointerMove(viewport);
      act(() => void vi.advanceTimersByTime(10000));
      expect(screen.getByText("已改選 羽球場B")).toBeTruthy();
      fireEvent.pointerLeave(viewport);
      act(() => void vi.advanceTimersByTime(2500));
      expect(screen.queryByText("已改選 羽球場B")).toBeNull();
    });
  });

  it("改選另一場地：清除原選取、Toast「已改選 羽球場B」、不顯示不相連提示", async () => {
    setup();
    await screen.findByRole("grid");
    press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
    press(cell(/羽球場B，11\/05 15:00–16:00/), " ");
    expect(screen.getByText("已改選 羽球場B")).toBeTruthy();
    expect(screen.queryByText(NOT_CONTIGUOUS)).toBeNull();
    expect(cell(/羽球場A，11\/05 12:00–13:00，可預約/)).toBeTruthy();
    expect(cell(/羽球場B，11\/05 15:00–16:00，已選取/)).toBeTruthy();
  });

  it("每日上限：已預約＋選取超過上限時顯示警示、超過時按鈕停用且文字改為「超過每日上限」；減少選取後恢復可送出", async () => {
    setup({ slots: (id, date) => res(200, slotsBody(id === 1 ? A : B, date, openHours, { booked_hours: 1, cap_hours: 2 })) });
    await screen.findByRole("grid");
    const btn = () => screen.getByRole("button", { name: /確認預約|超過每日上限/ }) as HTMLButtonElement;
    expect(btn().textContent).toBe("確認預約");
    expect(btn().disabled).toBe(true); // 尚未選取
    press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
    expect(btn().disabled).toBe(false);
    expect(screen.getByText("11/05 羽球場已預約 1 小時／上限 2 小時")).toBeTruthy();
    expect(screen.queryByText(/超過每日上限 2 小時/)).toBeNull();
    press(cell(/羽球場A，11\/05 13:00–14:00/), " ");
    expect(screen.getByText("11/05 羽球場已預約 1 小時，本次選取 2 小時，合計 3 小時，超過每日上限 2 小時。")).toBeTruthy();
    expect(screen.getByText("請減少選取的時段。")).toBeTruthy();
    expect(btn().textContent).toBe("超過每日上限");
    expect(btn().disabled).toBe(true);
    press(cell(/羽球場A，11\/05 13:00–14:00，已選取/), " ");
    expect(screen.queryByText(/超過每日上限 2 小時/)).toBeNull();
    expect(btn().textContent).toBe("確認預約");
    expect(btn().disabled).toBe(false);
  });

  it("換日期：以新使用日重新查詢並清掉選取", async () => {
    setup();
    await screen.findByRole("grid");
    press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
    fireEvent.click(screen.getByRole("button", { name: /11\/06（五）/ }));
    await waitFor(() =>
      expect(slotCalls().some((c) => (c[1] as unknown as { params: { query: { use_date: string } } }).params.query.use_date === "2026-11-06")).toBe(true),
    );
    await waitFor(() => expect(screen.getByText(/還沒選時段/)).toBeTruthy());
    expect(screen.getByRole("button", { name: /11\/06（五）/ }).getAttribute("aria-pressed")).toBe("true");
  });

  it("空狀態：有已預約格但沒有可預約格 → 「這一天的時段都已被預約」", async () => {
    setup({ slots: (id, date) => res(200, slotsBody(id === 1 ? A : B, date, (h) => (h >= 8 && h < 22 ? "booked" : "closed"))) });
    expect(await screen.findByText("這一天的時段都已被預約")).toBeTruthy();
    expect(screen.getByText("請改選其他使用日")).toBeTruthy();
    expect(screen.queryByRole("grid")).toBeNull();
  });

  it("空狀態：有未來的已預約格（其餘已結束）→ 仍是「這一天的時段都已被預約」", async () => {
    // server_now 10:00：8–10 點已結束、11–21 點被預約（開始時間晚於 server_now）
    // 瀏覽器時間刻意晚於 server_now（23:00）：若誤用瀏覽器時間，已預約格會全變成「過去」而顯示已結束文案
    setup({
      browserNow: "2026-11-05T23:00:00+08:00",
      slots: (id, date) => res(200, slotsBody(id === 1 ? A : B, date, (h) => (h < 8 || h >= 22 ? "closed" : h <= 10 ? "ended" : "booked"))),
    });
    expect(await screen.findByText("這一天的時段都已被預約")).toBeTruthy();
    expect(screen.queryByText("今天的時段都已結束")).toBeNull();
  });

  it("空狀態：沒有可預約格、已預約的只在過去、其餘已結束 → 「今天的時段都已結束」＋「請改選其他使用日」", async () => {
    // 8、9 點是過去的已預約（仍顯示已預約），10–21 點已結束；沒有未來的已預約格
    // 瀏覽器時間刻意早於 server_now（08:30）：若誤用瀏覽器時間，9 點的已預約格會變成「未來」而顯示已被預約文案
    setup({
      browserNow: "2026-11-05T08:30:00+08:00",
      slots: (id, date) => res(200, slotsBody(id === 1 ? A : B, date, (h) => (h < 8 || h >= 22 ? "closed" : h <= 9 ? "booked" : "ended"))),
    });
    expect(await screen.findByText("今天的時段都已結束")).toBeTruthy();
    expect(screen.getByText("請改選其他使用日")).toBeTruthy();
    expect(screen.queryByText("這一天的時段都已被預約")).toBeNull();
    expect(screen.queryByText("這一天沒有開放的時段")).toBeNull();
    expect(screen.queryByRole("grid")).toBeNull();
  });

  it("空狀態：只有已結束格、沒有已預約格 → 「今天的時段都已結束」", async () => {
    setup({ slots: (id, date) => res(200, slotsBody(id === 1 ? A : B, date, (h) => (h < 8 || h >= 22 ? "closed" : "ended"))) });
    expect(await screen.findByText("今天的時段都已結束")).toBeTruthy();
    expect(screen.queryByText("這一天沒有開放的時段")).toBeNull();
  });

  it("空狀態：沒有已預約格也沒有可預約格 → 「這一天沒有開放的時段」", async () => {
    setup({ slots: (id, date) => res(200, slotsBody(id === 1 ? A : B, date, () => "closed")) });
    expect(await screen.findByText("這一天沒有開放的時段")).toBeTruthy();
    expect(screen.getByText("請改選其他使用日")).toBeTruthy();
  });

  it("空狀態：沒有任何可預約場地 → 「這一天沒有開放的時段」", async () => {
    setup({ venues: [] });
    expect(await screen.findByText("這一天沒有開放的時段")).toBeTruthy();
    expect(screen.getByText("請改選其他使用日")).toBeTruthy();
    expect(screen.queryByRole("tablist")).toBeNull();
    expect(screen.queryByRole("group", { name: "選擇使用日" })).toBeNull();
    expect(screen.queryByText("選擇使用日")).toBeNull(); // 無場地時不畫日期選擇器，也不留永遠載入的 skeleton
    expect(document.querySelector(".animate-pulse")).toBeNull();
    expect(slotCalls()).toHaveLength(0);
  });

  it("OUT_OF_WINDOW：瀏覽器時鐘與伺服器不同天時，依 details 的伺服器今天重設日期並重查", async () => {
    setup({
      browserNow: "2026-11-20T10:00:00+08:00", // 瀏覽器的今天在伺服器窗口外
      slots: (id, date) =>
        date === "2026-11-05"
          ? res(200, slotsBody(id === 1 ? A : B, date, openHours))
          : fail(422, "OUT_OF_WINDOW", { today: "2026-11-05", window_days: 14 }),
    });
    expect(await screen.findByRole("grid")).toBeTruthy();
    const group = screen.getByRole("group", { name: "選擇使用日" });
    expect(within(group).getAllByRole("button")[0].getAttribute("aria-pressed")).toBe("true");
    expect(within(group).getAllByRole("button")[0].textContent).toContain("11/05");
  });

  it("查詢失敗顯示錯誤訊息", async () => {
    setup({ slots: () => fail(404, "NOT_FOUND") });
    expect((await screen.findByRole("alert")).textContent).toContain("找不到指定的資料");
  });

  describe("送出預約（Story 4.5）", () => {
    const created = {
      id: 9, status: "pending_payment", venue: { id: 1, name: "羽球場A" }, use_date: "2026-11-05",
      start_at: "2026-11-05T12:00:00+08:00", end_at: "2026-11-05T14:00:00+08:00", amount_payable: 400,
      payment_deadline: "2026-11-05T12:00:00+08:00", server_now: "2026-11-05T10:00:00+08:00",
    };

    it("摘要顯示預估繳費期限（取較早者）；送出帶場地、起點與時數；成功顯示「待繳費」、期限句與「立即付款」連結（帶預約 id）", async () => {
      setup();
      vi.mocked(api.POST).mockResolvedValue(res(201, created) as never);
      await screen.findByRole("grid");
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      press(cell(/羽球場A，11\/05 13:00–14:00/), " ");
      expect(screen.getByText("繳費期限")).toBeTruthy();
      expect(screen.getByText("11/05 12:00").tagName).toBe("STRONG"); // min(10:00＋24h, 12:00)
      fireEvent.click(screen.getByRole("button", { name: "確認預約" }));
      expect(await screen.findByText("待繳費")).toBeTruthy();
      expect(api.POST).toHaveBeenCalledWith("/api/v1/reservations", {
        body: { venue_id: 1, start_at: "2026-11-05T12:00:00+08:00", hours: 2 },
      });
      expect(screen.getByText(/剩約 2 小時/)).toBeTruthy();
      expect(screen.getByText("實付金額 NT$ 400")).toBeTruthy();
      const pay = screen.getByRole("link", { name: "立即付款" });
      expect(pay.getAttribute("href")).toBe("/pay?source_type=reservation&target=9&return_to=%2Fm%2Frecords%3Ftab%3Dreservations");
      expect(screen.queryByRole("button", { name: "確認預約" })).toBeNull();
    });

    it("時鐘快轉後重新查詢：確認步驟與成功卡的「剩約」都依新系統時間更新", async () => {
      const qc = setup();
      vi.mocked(api.POST).mockResolvedValue(res(201, created) as never);
      await screen.findByRole("grid");
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      expect(screen.getByText(/剩約 2 小時/)).toBeTruthy(); // 10:00 → 期限 12:00
      sysNow = "2026-11-05T11:00:30+08:00"; // 快轉 60.5 分鐘（瀏覽器時間不變）
      await act(async () => {
        await qc.invalidateQueries();
      });
      await waitFor(() => expect(screen.getByText(/剩約 59 分鐘/)).toBeTruthy());
      fireEvent.click(screen.getByRole("button", { name: "確認預約" }));
      await screen.findByText("待繳費");
      await waitFor(() => expect(screen.getByText(/剩約 59 分鐘/)).toBeTruthy()); // 成功卡：期限 12:00
      sysNow = "2026-11-05T11:30:00+08:00";
      await act(async () => {
        await qc.invalidateQueries();
      });
      await waitFor(() => expect(screen.getByText(/剩約 30 分鐘/)).toBeTruthy());
      sysNow = "2026-11-05T12:00:00+08:00";
      await act(async () => {
        await qc.invalidateQueries();
      });
      await waitFor(() => expect(screen.getByText(/已逾期/)).toBeTruthy());
    });

    it("「繼續預約同一天」：回到同一使用日與場地類型，空檔重新查詢、選取清空", async () => {
      setup();
      vi.mocked(api.POST).mockResolvedValue(res(201, created) as never);
      await screen.findByRole("grid");
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      fireEvent.click(screen.getByRole("button", { name: "確認預約" }));
      await screen.findByText("待繳費");
      await waitFor(() => expect(slotCalls().length).toBeGreaterThan(2)); // 成功後空檔重新查詢
      fireEvent.click(screen.getByRole("button", { name: "繼續預約同一天" }));
      expect(screen.queryByText("待繳費")).toBeNull();
      expect(screen.getByText("還沒選時段。點選左邊可預約的格子，連續的整點時段可以一次選多格。")).toBeTruthy();
      expect(screen.getByRole("tab", { name: "羽球場" }).getAttribute("aria-selected")).toBe("true");
      expect(screen.getByRole("button", { name: "確認預約" }).hasAttribute("disabled")).toBe(true);
    });

    it("時段被搶：顯示原因與建議行、清除選取並重新查詢", async () => {
      setup();
      vi.mocked(api.POST).mockResolvedValue(fail(409, "RESERVATION_OVERLAP") as never);
      await screen.findByRole("grid");
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      const before = slotCalls().length;
      fireEvent.click(screen.getByRole("button", { name: "確認預約" }));
      expect(await screen.findByText("時段已被預約")).toBeTruthy();
      expect(screen.getByText("請改選其他時段或其他場地。")).toBeTruthy();
      await waitFor(() => expect(slotCalls().length).toBeGreaterThan(before));
      expect(screen.getByText(/還沒選時段/)).toBeTruthy();
    });

    it.each([
      [{ reason: "maintenance" }, "此場地維修中，暫停開放", "請改選其他場地。"],
      [{ reason: "disabled" }, "此場地已停用", "請改選其他場地。"],
    ])("VENUE_CLOSED %j 依 reason 選主文與建議行", async (details, main, hint) => {
      setup();
      vi.mocked(api.POST).mockResolvedValue(fail(422, "VENUE_CLOSED", details) as never);
      await screen.findByRole("grid");
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      fireEvent.click(screen.getByRole("button", { name: "確認預約" }));
      expect(await screen.findByText(main)).toBeTruthy();
      expect(screen.getByText(hint)).toBeTruthy();
    });

    it("SUSPENDED（Story 7.2）：按鈕不停用，按下後才顯示含完整年份結束日的訊息與建議行", async () => {
      setup();
      vi.mocked(api.POST).mockResolvedValue(fail(422, "SUSPENDED", { end_date: "2026-12-16" }) as never);
      await screen.findByRole("grid");
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      const btn = screen.getByRole("button", { name: "確認預約" }) as HTMLButtonElement;
      expect(btn.disabled).toBe(false); // 事前不知道停權，按鈕照常可按
      fireEvent.click(btn);
      expect(await screen.findByText("您目前被停權至 2026/12/16，期間無法預約與報名")).toBeTruthy();
      expect(screen.getByText("停權期間仍可入場與取消既有預約；停權期滿後即可再預約與報名。")).toBeTruthy();
    });

    it("OUTSIDE_OPENING_HOURS 帶出開放時間與建議行", async () => {
      setup();
      vi.mocked(api.POST).mockResolvedValue(fail(422, "OUTSIDE_OPENING_HOURS", { open_time: "08:00", close_time: "22:00" }) as never);
      await screen.findByRole("grid");
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      fireEvent.click(screen.getByRole("button", { name: "確認預約" }));
      expect(await screen.findByText("所選時段不在開放時間內（開放 08:00–22:00）")).toBeTruthy();
      expect(screen.getByText("請改選開放時間內的整點時段。")).toBeTruthy();
    });

    it("成功後時鐘快轉過期限：改顯示「已超過繳費期限，無法付款」並隱藏「立即付款」", async () => {
      const qc = setup();
      vi.mocked(api.POST).mockResolvedValue(res(201, created) as never);
      await screen.findByRole("grid");
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      fireEvent.click(screen.getByRole("button", { name: "確認預約" }));
      await screen.findByRole("link", { name: "立即付款" });
      sysNow = "2026-11-05T12:00:00+08:00"; // 剛好等於期限即逾期
      await act(async () => {
        await qc.invalidateQueries();
      });
      await waitFor(() => expect(screen.getByText("已超過繳費期限，無法付款")).toBeTruthy());
      expect(screen.queryByRole("link", { name: "立即付款" })).toBeNull();
    });

    it("送出中按鈕停用並顯示「處理中…」，不會重複送出", async () => {
      setup();
      let release: (v: unknown) => void = () => {};
      vi.mocked(api.POST).mockReturnValue(new Promise((r) => (release = r)) as never);
      await screen.findByRole("grid");
      press(cell(/羽球場A，11\/05 12:00–13:00/), " ");
      fireEvent.click(screen.getByRole("button", { name: "確認預約" }));
      const busy = (await screen.findByRole("button", { name: "處理中…" })) as HTMLButtonElement;
      expect(busy.disabled).toBe(true);
      fireEvent.click(busy);
      expect(api.POST).toHaveBeenCalledTimes(1);
      release(res(201, created));
      await screen.findByText("待繳費");
    });
  });
});
