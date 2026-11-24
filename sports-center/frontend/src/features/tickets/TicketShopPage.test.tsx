// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import PaymentPage from "../payments/PaymentPage";
import TicketShopPage, { TICKET_RETURN_TO } from "./TicketShopPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const type = (id: number, over: object = {}) => ({
  id, name: `票種${id}`, venue_id: 1, venue_name: "健身房", kind: "punch_card", uses: 10, valid_days: 90,
  price: 1000, status: "active", created_at: "2026-11-01T00:00:00+08:00", ...over,
});

function mock(types: unknown[], amounts: Record<number, number | { status: number; code: string }>) {
  vi.mocked(api.GET).mockImplementation((async (path: string, opts?: { params?: { query?: { target?: number } } }) => {
    if (path === "/api/v1/ticket-types") return res(200, types);
    const a = amounts[opts!.params!.query!.target!];
    return typeof a === "number" ? res(200, { source_type: "member_ticket", item_name: "x", amount: a }) : res(a.status, undefined, { error: { code: a.code, message: "m" } });
  }) as never);
}
function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><TicketShopPage /></MemoryRouter></QueryClientProvider>);
}

const origScroll = Element.prototype.scrollIntoView;
afterEach(() => { cleanup(); vi.resetAllMocks(); Element.prototype.scrollIntoView = origScroll; });

const zoneOn = () => [...document.querySelectorAll("[data-highlighted]")].map((g) => g.getAttribute("data-zone"));

describe("TicketShopPage 樓層圖", () => {
  it("顯示 2F 與 B1 兩張地圖（含內部設施）；選健身房票種高亮 2F 健身房，選泳池票種高亮 B1 泳池", async () => {
    mock([type(1), type(2, { venue_name: "泳池", name: "泳池月票" })], { 1: 1000, 2: 1000 });
    setup();
    await screen.findByRole("list", { name: "票券列表" });
    const gym = screen.getByRole("img", { name: /^2F 樓層示意圖/ });
    const pool = screen.getByRole("img", { name: /^B1 樓層示意圖/ });
    expect(gym.textContent).toContain("重量訓練區");
    expect(pool.textContent).toContain("兒童戲水區");
    expect(zoneOn()).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：票種1" }));
    expect(zoneOn()).toEqual(["健身房"]);
    expect(gym.closest("section")!.querySelector("[data-highlighted]")).toBeTruthy();
    expect(pool.closest("section")!.querySelector("[data-highlighted]")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    expect(zoneOn()).toEqual(["泳池"]);
    expect(pool.closest("section")!.querySelector("[data-highlighted]")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    expect(zoneOn()).toEqual([]);
  });

  it("按下標示後捲到有該場地的那張地圖（健身房→2F、泳池→B1）；取消或對不到時不捲；按下後有看得見的樣式", async () => {
    const spy = vi.fn();
    Element.prototype.scrollIntoView = spy;
    mock([type(1), type(2, { venue_name: "泳池", name: "泳池月票" }), type(3, { venue_name: "不明場地", name: "怪票" })], { 1: 1, 2: 1, 3: 1 });
    setup();
    await screen.findByRole("list", { name: "票券列表" });
    const sec = (f: string) => screen.getByRole("img", { name: new RegExp(`^${f} 樓層示意圖`) }).closest("section");
    const gymBtn = screen.getByRole("button", { name: "在地圖標示場地：票種1" });
    expect(gymBtn.textContent).toBe("在地圖標示場地");
    fireEvent.click(gymBtn);
    expect(spy.mock.instances).toEqual([sec("2F")]);
    expect(gymBtn.textContent).toBe("✓在地圖標示場地");
    expect(gymBtn.className).toContain("aria-pressed:bg-member-accent");
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    expect(spy.mock.instances).toEqual([sec("2F"), sec("B1")]);
    expect(spy.mock.calls[1][0]).toMatchObject({ behavior: "smooth" });
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" })); // 取消
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：怪票" })); // 對不到
    expect(spy).toHaveBeenCalledTimes(2);
  });

  it("票種場地名對不到地圖：不高亮、不報錯；購買連結仍在", async () => {
    mock([type(1, { venue_name: "不明場地" })], { 1: 1000 });
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "在地圖標示場地：票種1" }));
    expect(zoneOn()).toEqual([]);
    expect(screen.getByRole("link", { name: "購買 票種1" })).toBeTruthy();
  });
});

describe("TicketShopPage", () => {
  it("沒有上架票種：顯示空狀態", async () => {
    mock([], {});
    setup();
    expect(await screen.findByText("目前沒有上架的票券")).toBeTruthy();
    expect(vi.mocked(api.GET).mock.calls[0][1]).toEqual({ params: { query: { status: "active" } } });
  });

  it("折扣價低於原價：並列原價與折後價；無折扣只顯示一個價格", async () => {
    mock([type(1), type(2, { kind: "monthly", uses: null, valid_days: 30, price: 900 })], { 1: 500, 2: 900 });
    setup();
    // 價格以視覺隱藏文字標示角色（不用 aria-label：<s>／<strong> 是 generic 角色，標籤常被忽略）
    expect((await screen.findByText("NT$ 500")).textContent).toBe("您的價格 NT$ 500");
    expect(screen.getByText("NT$ 1,000").textContent).toBe("原價 NT$ 1,000");
    expect(screen.getByText("NT$ 900").textContent).toBe("您的價格 NT$ 900");
    expect(screen.getAllByText(/原價/)).toHaveLength(1);
    expect(screen.getByText(/計次卡｜健身房｜10 次，自購買日起 90 天內有效/)).toBeTruthy();
    expect(screen.getByText(/月票｜健身房｜自購買日起 30 天內有效/)).toBeTruthy();
  });

  it("購買連結帶來源類型、票種與返回付款紀錄", async () => {
    mock([type(7)], { 7: 1000 });
    setup();
    const href = (await screen.findByRole("link", { name: "購買 票種7" })).getAttribute("href");
    expect(href).toBe(`/pay?source_type=member_ticket&target=7&return_to=${encodeURIComponent(TICKET_RETURN_TO)}`);
    expect(TICKET_RETURN_TO).toBe("/m/records?tab=tickets");
  });

  it("單一票種取價失敗：該列顯示錯誤，其他列照常", async () => {
    mock([type(1), type(2)], { 1: 1000, 2: { status: 422, code: "TICKET_TYPE_UNAVAILABLE" } });
    setup();
    expect((await screen.findByRole("alert")).textContent).toBe("此票券已下架，無法購買");
    expect(screen.getByText("NT$ 1,000").textContent).toBe("您的價格 NT$ 1,000");
  });

  it("場地維修中／停用（TICKET_VENUE_UNAVAILABLE）：該列顯示中文原因，其他列照常", async () => {
    mock([type(1), type(2)], { 1: 1000, 2: { status: 422, code: "TICKET_VENUE_UNAVAILABLE" } });
    setup();
    expect((await screen.findByRole("alert")).textContent).toBe("此場地目前不開放，無法購買票券");
    expect(screen.getByText("NT$ 1,000").textContent).toBe("您的價格 NT$ 1,000");
  });

  it("清單載入失敗：顯示錯誤訊息", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(500, undefined, { error: { code: "INTERNAL_ERROR", message: "x" } }) as never);
    setup();
    expect((await screen.findByRole("alert")).textContent).toBe("系統發生錯誤，請稍後再試");
  });

  it("商店取得折後價後進付款頁：兩頁共用同一個 QueryClient，付款頁仍正常顯示項目與金額", async () => {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/ticket-types") return res(200, [type(7, { name: "10 次計次卡" })]);
      return res(200, { source_type: "member_ticket", item_name: "10 次計次卡", amount: 500 });
    }) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={["/m/tickets"]}>
          <Routes>
            <Route path="/m/tickets" element={<TicketShopPage />} />
            <Route path="/pay" element={<PaymentPage />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByText("NT$ 500"); // 商店已把折後價放進快取
    fireEvent.click(screen.getByRole("link", { name: "購買 10 次計次卡" }));
    expect(await screen.findByRole("button", { name: "付款成功" })).toBeTruthy();
    expect(screen.getByText("10 次計次卡")).toBeTruthy();
    expect(screen.getByText("NT$ 500")).toBeTruthy();
  });
});

/** 模擬視窗寬度：wide=true 為 ≥1024px 雙欄。回傳的函式可在掛載後改變寬度並觸發 change 事件。 */
function mockViewport(wide: boolean) {
  let cur = wide;
  const listeners = new Set<() => void>();
  window.matchMedia = ((q: string) => ({
    get matches() { return q.includes("min-width: 1024px") ? cur : false; },
    media: q,
    addEventListener: (_: string, f: () => void) => listeners.add(f),
    removeEventListener: (_: string, f: () => void) => listeners.delete(f),
  }) as unknown as MediaQueryList) as never;
  return (next: boolean) => { cur = next; act(() => listeners.forEach((f) => f())); };
}

describe("TicketShopPage 雙欄版面（≥1024px）", () => {
  const original = window.matchMedia;
  afterEach(() => { window.matchMedia = original; });
  const pool = () => type(2, { venue_name: "泳池", name: "泳池月票" });

  it("側欄只有一張圖＋2F／B1 分頁（預設 2F）；點 B1 分頁切圖，方向鍵可切換", async () => {
    mockViewport(true);
    mock([type(1), pool()], { 1: 1, 2: 1 });
    setup();
    await screen.findByRole("list", { name: "票券列表" });
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((x) => x.textContent)).toEqual(["2F 健身房", "B1 泳池"]);
    expect(screen.getByRole("tablist", { name: "選擇樓層" })).toBeTruthy();
    expect(tabs[0].getAttribute("aria-selected")).toBe("true");
    expect(screen.getAllByRole("img", { name: /樓層示意圖/ })).toHaveLength(1);
    expect(screen.getByRole("img", { name: /^2F 樓層示意圖/ })).toBeTruthy();
    tabs[0].focus();
    fireEvent.keyDown(tabs[0], { key: "ArrowRight" }); // 方向鍵：移到 B1 並啟用
    await waitFor(() => expect(screen.getByRole("tab", { name: "B1 泳池" }).getAttribute("aria-selected")).toBe("true"));
    expect(screen.getByRole("img", { name: /^B1 樓層示意圖/ })).toBeTruthy();
    expect(screen.queryByRole("img", { name: /^2F 樓層示意圖/ })).toBeNull();
    fireEvent.keyDown(screen.getByRole("tab", { name: "B1 泳池" }), { key: "ArrowLeft" });
    await waitFor(() => expect(screen.getByRole("img", { name: /^2F 樓層示意圖/ })).toBeTruthy());
    fireEvent.mouseDown(screen.getByRole("tab", { name: "B1 泳池" }), { button: 0, ctrlKey: false }); // 滑鼠點擊同樣可切
    expect(screen.getByRole("img", { name: /^B1 樓層示意圖/ })).toBeTruthy();
  });

  it("按 B1 的票：自動切到 B1 並標示泳池；按回 2F 的票切回 2F；對不到樓層的票不改樓層", async () => {
    mockViewport(true);
    mock([type(1), pool(), type(3, { venue_name: "不明場地", name: "怪票" })], { 1: 1, 2: 1, 3: 1 });
    setup();
    await screen.findByRole("list", { name: "票券列表" });
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    expect(screen.getByRole("tab", { name: "B1 泳池" }).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("img", { name: /^B1 樓層示意圖/ })).toBeTruthy();
    expect(zoneOn()).toEqual(["泳池"]);
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：票種1" }));
    expect(screen.getByRole("tab", { name: "2F 健身房" }).getAttribute("aria-selected")).toBe("true");
    expect(zoneOn()).toEqual(["健身房"]);
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：怪票" })); // 對不到：停在 B1，只換按下狀態
    expect(screen.getByRole("tab", { name: "B1 泳池" }).getAttribute("aria-selected")).toBe("true");
    expect(screen.getByRole("button", { name: "在地圖標示場地：怪票" }).getAttribute("aria-pressed")).toBe("true");
    expect(zoneOn()).toEqual([]);
  });

  it("被標示的卡片有萊姆綠外框；切換到另一張或取消後移到該張／消失", async () => {
    mockViewport(true);
    mock([type(1), pool()], { 1: 1, 2: 1 });
    setup();
    const list = await screen.findByRole("list", { name: "票券列表" });
    const card = (n: string) => within(list).getByRole("heading", { name: n }).closest("[data-slot=card]") as HTMLElement;
    expect(list.querySelectorAll("[data-map-marked]")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：票種1" }));
    expect(card("票種1").getAttribute("data-map-marked")).toBe("true");
    expect(card("票種1").className).toContain("ring-member-accent");
    expect(card("泳池月票").getAttribute("data-map-marked")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    expect(card("票種1").getAttribute("data-map-marked")).toBeNull();
    expect(card("泳池月票").className).toContain("ring-member-accent");
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    expect(list.querySelectorAll("[data-map-marked]")).toHaveLength(0);
  });

  it("單欄標示 B1 票後拉寬進雙欄：側欄切到 B1 並高亮泳池；拉回單欄兩張圖都在", async () => {
    const setWide = mockViewport(false);
    mock([type(1), pool()], { 1: 1, 2: 1 });
    setup();
    await screen.findByRole("list", { name: "票券列表" });
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    expect(screen.queryByRole("tablist")).toBeNull();
    setWide(true);
    expect(screen.getByRole("tab", { name: "B1 泳池" }).getAttribute("aria-selected")).toBe("true");
    expect(screen.getAllByRole("img", { name: /樓層示意圖/ })).toHaveLength(1);
    expect(zoneOn()).toEqual(["泳池"]);
    setWide(false);
    expect(screen.queryByRole("tablist")).toBeNull();
    expect(screen.getAllByRole("img", { name: /樓層示意圖/ })).toHaveLength(2);
    expect(zoneOn()).toEqual(["泳池"]);
  });

  it("票券網格 class：≥1200px 三欄與 lg 同用 rem 單位（px 的 min-[…] 在 Tailwind v4 排在 lg 之前會被蓋掉）", async () => {
    mockViewport(true);
    mock([type(1)], { 1: 1 });
    setup();
    const cls = (await screen.findByRole("list", { name: "票券列表" })).className;
    expect(cls).toContain("lg:grid-cols-2");
    expect(cls).toContain("min-[75rem]:grid-cols-3");
    expect(cls).not.toMatch(/min-\[\d+px\]/);
  });

  it("雙欄時按標示不捲動；單欄時照舊捲到對應那張", async () => {
    const spy = vi.fn();
    Element.prototype.scrollIntoView = spy;
    mockViewport(true);
    mock([type(1), pool()], { 1: 1, 2: 1 });
    setup();
    await screen.findByRole("list", { name: "票券列表" });
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    expect(spy).not.toHaveBeenCalled();
    cleanup();
    mockViewport(false);
    mock([type(1), pool()], { 1: 1, 2: 1 });
    setup();
    await screen.findByRole("list", { name: "票券列表" });
    expect(screen.queryByRole("tablist")).toBeNull();
    expect(screen.getAllByRole("img", { name: /樓層示意圖/ })).toHaveLength(2);
    fireEvent.click(screen.getByRole("button", { name: "在地圖標示場地：泳池月票" }));
    expect(spy).toHaveBeenCalledTimes(1);
  });
});
