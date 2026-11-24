// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import MemberCoursesPage from "./MemberCoursesPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const session = (id: number, remaining: number, amount = 400, extra: Record<string, unknown> = {}) => ({
  id, course_id: 1, course_name: "瑜珈入門", coach_id: 20, coach_name: "教練一", classroom_id: 30, classroom_name: "韻律教室",
  session_date: "2026-11-20", start_at: "2026-11-20T10:00:00+08:00", end_at: "2026-11-20T11:00:00+08:00", status: "open",
  remaining_seats: remaining, amount_payable: amount, waitlist_open: false, my_waitlist_position: null, waitlist_cutoff_hours: 2,
  ...extra,
});

function setup(result: unknown) {
  vi.mocked(api.GET).mockResolvedValue(result as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <MemberCoursesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("會員課程場次頁樓層圖", () => {
  const zoneOn = () => [...document.querySelectorAll("[data-highlighted]")].map((g) => g.getAttribute("data-zone"));
  const origScroll = Element.prototype.scrollIntoView;
  afterEach(() => {
    Element.prototype.scrollIntoView = origScroll;
    cleanup();
    vi.resetAllMocks();
  });

  it("顯示 4F 地圖；按場次的「在地圖標示教室」高亮該場次的教室，再按一次取消", async () => {
    setup(res(200, [session(7, 2, 200, { classroom_name: "瑜伽教室", course_name: "晨間瑜伽" }), session(8, 2, 200, { classroom_name: "飛輪教室", course_name: "飛輪燃脂" })]));
    await screen.findByRole("list", { name: "課程場次列表" });
    expect(screen.getByRole("img", { name: /^4F 樓層示意圖/ })).toBeTruthy();
    expect(zoneOn()).toEqual([]);
    const b1 = screen.getByRole("button", { name: "在地圖標示教室：瑜伽教室（晨間瑜伽）" });
    const b2 = screen.getByRole("button", { name: /^在地圖標示教室：飛輪教室/ });
    expect(b1.getAttribute("aria-pressed")).toBe("false");
    expect(b1.textContent).toBe("在地圖標示教室");
    expect(within(b1).queryByTestId("map-pick-check")).toBeNull();
    fireEvent.click(b1);
    expect(zoneOn()).toEqual(["瑜伽教室"]);
    expect(b1.getAttribute("aria-pressed")).toBe("true");
    // 可見文字固定、名稱以可見文字開頭；按下後另有看得見的樣式（✓＋aria-pressed 樣式類別），不只靠 aria-pressed
    expect(b1.textContent).toBe("✓在地圖標示教室");
    expect(b1.className).toContain("aria-pressed:bg-member-accent");
    fireEvent.click(b2);
    expect(zoneOn()).toEqual(["飛輪教室"]);
    expect(b1.getAttribute("aria-pressed")).toBe("false");
    fireEvent.click(b2);
    expect(zoneOn()).toEqual([]);
  });

  it("按下標示後把 4F 地圖捲進畫面；取消或教室對不到地圖時不捲", async () => {
    const spy = vi.fn();
    Element.prototype.scrollIntoView = spy;
    setup(res(200, [session(7, 2, 200, { classroom_name: "瑜伽教室" }), session(8, 2, 200, { classroom_name: "多功能教室", course_name: "其他課" })]));
    await screen.findByRole("list", { name: "課程場次列表" });
    const map = screen.getByRole("img", { name: /^4F 樓層示意圖/ }).closest("section")!;
    fireEvent.click(screen.getByRole("button", { name: /^在地圖標示教室：瑜伽教室/ }));
    expect(spy).toHaveBeenCalledTimes(1);
    expect(spy.mock.instances[0]).toBe(map);
    expect(spy.mock.calls[0][0]).toMatchObject({ behavior: "smooth" });
    fireEvent.click(screen.getByRole("button", { name: /^在地圖標示教室：瑜伽教室/ })); // 取消
    expect(spy).toHaveBeenCalledTimes(1);
    fireEvent.click(screen.getByRole("button", { name: /^在地圖標示教室：多功能教室/ })); // 對不到
    expect(spy).toHaveBeenCalledTimes(1);
  });

  it("偏好減少動態：捲動不做動畫（behavior auto）", async () => {
    const spy = vi.fn();
    Element.prototype.scrollIntoView = spy;
    const original = window.matchMedia;
    window.matchMedia = ((q: string) => ({ matches: q.includes("reduce"), media: q }) as MediaQueryList) as never;
    try {
      setup(res(200, [session(7, 2, 200, { classroom_name: "瑜伽教室" })]));
      await screen.findByRole("list", { name: "課程場次列表" });
      fireEvent.click(screen.getByRole("button", { name: /^在地圖標示教室：瑜伽教室/ }));
      expect(spy.mock.calls[0][0]).toMatchObject({ behavior: "auto" });
    } finally {
      window.matchMedia = original;
    }
  });

  it("被標示的場次卡有萊姆綠外框，取消後消失", async () => {
    setup(res(200, [session(7, 2, 200, { classroom_name: "瑜伽教室" }), session(8, 2, 200, { classroom_name: "飛輪教室", course_name: "飛輪燃脂" })]));
    const list = await screen.findByRole("list", { name: "課程場次列表" });
    const btn = screen.getByRole("button", { name: /^在地圖標示教室：瑜伽教室/ });
    expect(list.querySelectorAll("[data-map-marked]")).toHaveLength(0);
    fireEvent.click(btn);
    const marked = list.querySelectorAll("[data-map-marked]");
    expect(marked).toHaveLength(1);
    expect(marked[0].className).toContain("ring-member-accent");
    expect(btn.closest("[data-slot=card]")).toBe(marked[0]);
    fireEvent.click(btn);
    expect(list.querySelectorAll("[data-map-marked]")).toHaveLength(0);
  });

  it("雙欄（≥1024px）時按標示不捲動；單欄時捲動", async () => {
    const spy = vi.fn();
    Element.prototype.scrollIntoView = spy;
    const original = window.matchMedia;
    try {
      for (const wide of [true, false]) {
        spy.mockClear();
        window.matchMedia = ((q: string) => ({ matches: q.includes("min-width: 1024px") ? wide : false, media: q }) as MediaQueryList) as never;
        setup(res(200, [session(7, 2, 200, { classroom_name: "瑜伽教室" })]));
        await screen.findByRole("list", { name: "課程場次列表" });
        fireEvent.click(screen.getByRole("button", { name: /^在地圖標示教室：瑜伽教室/ }));
        expect(spy).toHaveBeenCalledTimes(wide ? 0 : 1);
        expect(zoneOn()).toEqual(["瑜伽教室"]); // 不捲動但仍高亮
        cleanup();
      }
    } finally {
      window.matchMedia = original;
    }
  });

  it("教室名稱對不到地圖：不高亮、不報錯", async () => {
    setup(res(200, [session(7, 2, 200, { classroom_name: "多功能教室" })]));
    await screen.findByRole("list", { name: "課程場次列表" });
    fireEvent.click(screen.getByRole("button", { name: /^在地圖標示教室：多功能教室/ }));
    expect(zoneOn()).toEqual([]);
    expect(screen.getByRole("img", { name: /^4F 樓層示意圖/ })).toBeTruthy();
  });
});

describe("會員課程場次頁（Story 8.3）", () => {
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("列出教練、教室、時間、剩餘名額與後端算的實付金額；報名連到模擬付款頁", async () => {
    setup(res(200, [session(7, 2, 200)]));
    const list = await screen.findByRole("list", { name: "課程場次列表" });
    expect(within(list).getByText("剩 2 名")).toBeTruthy();
    expect(within(list).getByText(/2026\/11\/20 10:00–11:00｜韻律教室｜教練 教練一/)).toBeTruthy();
    expect(within(list).getByText("NT$ 200")).toBeTruthy();
    const link = within(list).getByRole("link", { name: /^報名 瑜珈入門/ });
    expect(link.getAttribute("href")).toBe("/pay?source_type=enrollment&target=7&return_to=%2Fm%2Frecords%3Ftab%3Dcourses");
  });

  it("額滿但不開放候補：顯示額滿與 WAITLIST_CLOSED 說明，沒有報名也沒有加入候補鈕", async () => {
    setup(res(200, [session(7, 0)]));
    const list = await screen.findByRole("list", { name: "課程場次列表" });
    expect(within(list).getByText("額滿")).toBeTruthy();
    expect(within(list).queryByRole("link")).toBeNull();
    // 額滿且不開放候補：列表內唯一的按鈕只能是「在地圖標示教室」（沒有候補、報名等其他動作）
    expect(within(list).getAllByRole("button").map((b) => b.getAttribute("aria-label"))).toEqual(["在地圖標示教室：韻律教室（瑜珈入門）"]);
    expect(within(list).getByText(/距開始 2 小時以內，已額滿且不開放候補/)).toBeTruthy();
  });

  it("額滿且開放候補：加入候補鈕開確認對話（預設焦點在返回），確認後呼叫 API 並重取清單顯示候補順位", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce(res(200, [session(7, 0, 400, { waitlist_open: true })]) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { enrollment_id: 1, session_id: 7, status: "waitlisted", position: 3 }) as never);
    vi.mocked(api.GET).mockResolvedValue(res(200, [session(7, 0, 400, { waitlist_open: true, my_waitlist_position: 3 })]) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <MemberCoursesPage />
        </MemoryRouter>
      </QueryClientProvider>,
    );
    fireEvent.click(await screen.findByRole("button", { name: /^加入候補 瑜珈入門/ }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText("候補確認")).toBeTruthy();
    expect(dialog.textContent).toContain("候補不需先付款");
    expect(dialog.textContent).toContain("開始前 2 小時");
    expect(document.activeElement?.textContent).toBe("返回");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認加入候補" }));
    expect(await screen.findByText("候補順位 3")).toBeTruthy();
    expect(vi.mocked(api.POST).mock.calls[0][0]).toBe("/api/v1/sessions/{session_id}/waitlist");
    expect(screen.queryByRole("button", { name: /^加入候補/ })).toBeNull();
  });

  it("加入候補失敗：對話不關閉，就地顯示錯誤", async () => {
    vi.mocked(api.POST).mockResolvedValue(res(422, undefined, { error: { code: "SUSPENDED", message: "x", details: { end_date: "2026-12-01" } } }) as never);
    setup(res(200, [session(7, 0, 400, { waitlist_open: true })]));
    fireEvent.click(await screen.findByRole("button", { name: /^加入候補/ }));
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "確認加入候補" }));
    await waitFor(() => expect(within(screen.getByRole("alertdialog")).getByRole("alert").textContent).toContain("停權至 2026/12/01"));
  });

  it("加入候補遇 ALREADY_ENROLLED（清單過時）：對話維持開啟顯示錯誤，並重新載入清單", async () => {
    vi.mocked(api.POST).mockResolvedValue(res(409, undefined, { error: { code: "ALREADY_ENROLLED", message: "x", details: {} } }) as never);
    setup(res(200, [session(7, 0, 400, { waitlist_open: true })]));
    fireEvent.click(await screen.findByRole("button", { name: /^加入候補/ }));
    const before = vi.mocked(api.GET).mock.calls.length;
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "確認加入候補" }));
    await waitFor(() => expect(within(screen.getByRole("alertdialog")).getByRole("alert").textContent).toContain("已報名或候補"));
    await waitFor(() => expect(vi.mocked(api.GET).mock.calls.length).toBeGreaterThan(before));
  });

  it("已候補者不顯示加入鈕，顯示候補順位", async () => {
    setup(res(200, [session(7, 0, 400, { waitlist_open: true, my_waitlist_position: 2 })]));
    expect(await screen.findByText("候補順位 2")).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^加入候補/ })).toBeNull();
  });

  it("已有有效報名者（already_enrolled）：額滿也不顯示候補區（不顯示加入鈕、也不顯示不開放候補說明）", async () => {
    setup(res(200, [session(7, 0, 400, { waitlist_open: true, already_enrolled: true, my_enrollment_status: "enrolled" })]));
    expect(await screen.findByText("額滿")).toBeTruthy();
    expect(screen.getByText("已報名")).toBeTruthy(); // Story 8.9：已報名徽章
    expect(screen.queryByRole("button", { name: /^加入候補/ })).toBeNull();
    expect(screen.queryByText(/不開放候補/)).toBeNull();
  });

  it("已報名且有剩餘名額：有「已報名」徽章，沒有「報名」連結", async () => {
    setup(res(200, [session(7, 2, 400, { already_enrolled: true, my_enrollment_status: "enrolled" })]));
    expect(await screen.findByText("已報名")).toBeTruthy();
    expect(screen.queryByRole("link", { name: /^報名/ })).toBeNull();
  });

  it("徽章依報名狀態：待繳費連到課程報名分頁、候補顯示「候補順位 N」、出席／缺席用狀態字典", async () => {
    setup(res(200, [
      session(1, 2, 400, { already_enrolled: true, my_enrollment_status: "pending_payment" }),
      session(2, 0, 400, { already_enrolled: true, my_enrollment_status: "waitlisted", my_waitlist_position: 3 }),
      session(3, 2, 400, { already_enrolled: true, my_enrollment_status: "attended" }),
      session(4, 2, 400, { already_enrolled: true, my_enrollment_status: "absent" }),
    ]));
    expect(await screen.findByText("待繳費")).toBeTruthy();
    expect(screen.getByRole("link", { name: "前往付款" }).getAttribute("href")).toBe("/m/records?tab=courses");
    expect(screen.getByText("候補順位 3")).toBeTruthy();
    expect(screen.getByText("出席")).toBeTruthy();
    expect(screen.getByText("缺席")).toBeTruthy();
    expect(screen.queryByText("已報名")).toBeNull();
    expect(screen.queryByRole("link", { name: /^報名/ })).toBeNull();
  });

  it("沒有場次：顯示「目前沒有開放報名的場次」", async () => {
    setup(res(200, []));
    expect(await screen.findByText("目前沒有開放報名的場次")).toBeTruthy();
  });

  it("載入失敗：role=alert 顯示中文訊息", async () => {
    setup(res(500, undefined, { error: { code: "INTERNAL_ERROR", message: "x", details: {} } }));
    expect((await screen.findByRole("alert")).textContent).not.toBe("");
  });
});
