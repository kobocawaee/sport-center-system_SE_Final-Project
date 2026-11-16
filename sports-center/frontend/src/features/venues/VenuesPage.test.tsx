// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import VenuesPage from "./VenuesPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const admin: Me = { kind: "staff", id: 1, role: "sys_admin", permissions: ["manage_venue"] };
const venue = (id: number, name: string, venue_type: string, usage_mode: string, status = "open") => ({
  id, name, venue_type, usage_mode, capacity: 4, open_time: "08:00", close_time: "22:00", status, created_at: "2026-11-13T10:00:00+08:00",
});
const rows = [
  venue(1, "羽球場A", "羽球場", "reservation"),
  venue(2, "羽球場B", "羽球場", "reservation", "maintenance"),
  venue(3, "健身房", "健身房", "entry", "disabled"),
];
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });

function setup(list: unknown[] = rows) {
  vi.mocked(api.GET).mockImplementation((async (path: string) =>
    path === "/api/v1/auth/me" ? res(200, admin) : res(200, list)) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <VenuesPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const typed = [venue(1, "羽球場A", "Badminton", "reservation"), venue(2, "健身房", "健身房", "entry")];

describe("VenuesPage", () => {
  beforeEach(() => {
    vi.mocked(api.POST).mockReset();
    vi.mocked(api.PATCH).mockReset();
  });
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("清單用 include_inactive=true，顯示中文使用方式與全部狀態", async () => {
    setup();
    const table = await screen.findByRole("table", { name: "場地列表" });
    expect(within(table).getAllByText("預約制")).toHaveLength(2);
    expect(within(table).getByText("入場制")).toBeTruthy();
    expect(within(table).getAllByText("維修中").length).toBeGreaterThan(0);
    expect(within(table).getAllByText("停用").length).toBeGreaterThan(0);
    const call = vi.mocked(api.GET).mock.calls.find((c) => c[0] === "/api/v1/venues");
    expect(call?.[1]).toEqual({ params: { query: { include_inactive: true } } });
    expect(document.title).toBe("場地維護｜運動中心");
  });

  it("狀態切換先開確認對話，焦點在「返回」；返回後不送出", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "改為維修中：羽球場A" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText("將羽球場A改為維修中")).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(within(dialog).getByRole("button", { name: "返回" })));
    fireEvent.click(within(dialog).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(api.PATCH).not.toHaveBeenCalled();
  });

  it("確認後送出 PATCH status，成功顯示訊息", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, venue(1, "羽球場A", "羽球場", "reservation", "disabled")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "改為停用：羽球場A" }));
    fireEvent.click(await screen.findByRole("button", { name: "確認停用" }));
    await waitFor(() => expect(api.PATCH).toHaveBeenCalledWith("/api/v1/venues/{venue_id}", { params: { path: { venue_id: 1 } }, body: { status: "disabled" } }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect((await screen.findByRole("status")).textContent).toContain("羽球場A");
  });

  it("確認後清單更新：重新抓取並反映新狀態", async () => {
    let list = rows;
    vi.mocked(api.GET).mockImplementation((async (path: string) =>
      path === "/api/v1/auth/me" ? res(200, admin) : res(200, list)) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <AuthProvider>
            <VenuesPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    vi.mocked(api.PATCH).mockImplementation((async () => {
      list = [venue(1, "羽球場A", "羽球場", "reservation", "disabled"), rows[1], rows[2]];
      return res(200, list[0]);
    }) as never);
    fireEvent.click(await screen.findByRole("button", { name: "改為停用：羽球場A" }));
    fireEvent.click(await screen.findByRole("button", { name: "確認停用" }));
    // 羽球場A 已是停用：不再提供「改為停用」，而是「改為開放」
    await waitFor(() => expect(screen.queryByRole("button", { name: "改為停用：羽球場A" })).toBeNull());
    expect(screen.getByRole("button", { name: "改為開放：羽球場A" })).toBeTruthy();
  });

  it("狀態切換遇 401：登出（導回登入），不停在對話裡", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(401, "UNAUTHENTICATED") as never);
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    fireEvent.click(await screen.findByRole("button", { name: "改為維修中：羽球場A" }));
    fireEvent.click(await screen.findByRole("button", { name: "確認改為維修中" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledWith("/api/v1/auth/logout"));
  });

  it("編輯：只送出有變更的欄位；沒有變更直接返回、不送出", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, { ...rows[0], capacity: 6 }) as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：羽球場A" }));
    let form = await screen.findByRole("form", { name: "編輯場地" });
    fireEvent.click(within(form).getByRole("button", { name: "儲存" })); // 未修改
    await waitFor(() => expect(screen.queryByRole("form", { name: "編輯場地" })).toBeNull());
    expect(api.PATCH).not.toHaveBeenCalled();

    fireEvent.click(await screen.findByRole("button", { name: "編輯：羽球場A" }));
    form = await screen.findByRole("form", { name: "編輯場地" });
    fireEvent.change(within(form).getByLabelText("容量"), { target: { value: "6" } });
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/venues/{venue_id}", { params: { path: { venue_id: 1 } }, body: { capacity: 6 } }),
    );
  });

  it("類型不分大小寫：已有 Badminton 時輸入 badminton 不提供新增，選用既有寫法", async () => {
    setup(typed);
    fireEvent.click(await screen.findByRole("button", { name: "新增場地" }));
    const form = await screen.findByRole("form", { name: "新增場地" });
    fireEvent.click(within(form).getByRole("combobox", { name: "場地類型" }));
    fireEvent.change(await screen.findByPlaceholderText("搜尋或輸入新類型"), { target: { value: "badminton" } });
    expect(screen.queryByText(/新增「/)).toBeNull();
    fireEvent.click(await screen.findByRole("option", { name: "Badminton" }));
    expect(within(form).getByRole("combobox", { name: "場地類型" }).textContent).toContain("Badminton");
  });

  it("切換失敗：對話保持開啟，依 code 顯示中文錯誤", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(404, "NOT_FOUND") as never);
    fireEvent.click(await screen.findByRole("button", { name: "改為維修中：羽球場A" }));
    fireEvent.click(await screen.findByRole("button", { name: "確認改為維修中" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("找不到指定的資料");
    expect(screen.getByRole("alertdialog")).toBeTruthy();
  });

  describe("受影響清單對話（Story 6.4）", () => {
    const resv = (id: number, status: "pending_payment" | "confirmed", name: string, no: string, refundable: number) => ({
      id, status, use_date: "2026-11-20", start_at: `2026-11-20T${10 + id}:00:00+08:00`, end_at: `2026-11-20T${11 + id}:00:00+08:00`,
      member: { id, name, member_no: no }, refundable_amount: refundable,
    });
    const list2 = { reservations: [resv(1, "pending_payment", "王小明", "M000001", 0), resv(2, "confirmed", "李小華", "M000002", 300)], refund_total: 300 };
    const conflict = (l: typeof list2) => fail(409, "VENUE_HAS_FUTURE_RESERVATIONS", l);
    const closed = venue(1, "羽球場A", "羽球場", "reservation", "maintenance");

    function setupWithClient() {
      vi.mocked(api.GET).mockImplementation((async (path: string) =>
        path === "/api/v1/auth/me" ? res(200, admin) : res(200, rows)) as never);
      const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
      const spy = vi.spyOn(qc, "invalidateQueries");
      render(
        <QueryClientProvider client={qc}>
          <MemoryRouter>
            <AuthProvider>
              <VenuesPage />
            </AuthProvider>
          </MemoryRouter>
        </QueryClientProvider>,
      );
      return spy;
    }

    async function openList() {
      vi.mocked(api.PATCH).mockResolvedValueOnce(conflict(list2) as never);
      fireEvent.click(await screen.findByRole("button", { name: "改為維修中：羽球場A" }));
      fireEvent.click(await screen.findByRole("button", { name: "確認改為維修中" }));
      return await screen.findByRole("list", { name: "受影響的預約" });
    }

    it("後端回 409：對話改為清單，列出會員、時段、狀態、可退金額與退款總額；第一次送出不帶 confirm", async () => {
      setupWithClient();
      const ul = await openList();
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/venues/{venue_id}", { params: { path: { venue_id: 1 } }, body: { status: "maintenance" } });
      const items = within(ul).getAllByRole("listitem");
      expect(items).toHaveLength(2);
      expect(items[0].textContent).toContain("王小明（M000001）");
      expect(items[0].textContent).toContain("11/20 11:00–12:00");
      expect(items[0].textContent).toContain("待繳費");
      expect(items[0].textContent).toContain("不退款");
      expect(items[1].textContent).toContain("已確認");
      expect(items[1].textContent).toContain("可退 NT$ 300");
      const dialog = screen.getByRole("alertdialog");
      expect(dialog.textContent).toContain("已確認者全額退款、待繳費者不退款、將通知每位會員");
      expect(dialog.textContent).toContain("退款總額 NT$ 300");
      expect(within(dialog).getByRole("button", { name: "確認改為維修中" })).toBeTruthy();
      expect(within(dialog).getByRole("button", { name: "返回" })).toBeTruthy();
    });

    it("確認：送出 confirm=true 與看到的預約 id＋狀態；成功關閉對話並顯示 Toast；相關快取失效", async () => {
      const spy = setupWithClient();
      await openList();
      vi.mocked(api.PATCH).mockResolvedValueOnce(res(200, closed) as never);
      fireEvent.click(screen.getByRole("button", { name: "確認改為維修中" }));
      await waitFor(() =>
        expect(api.PATCH).toHaveBeenLastCalledWith("/api/v1/venues/{venue_id}", {
          params: { path: { venue_id: 1 } },
          body: { status: "maintenance", confirm: true, seen_reservations: [{ id: 1, status: "pending_payment" }, { id: 2, status: "confirmed" }] },
        }),
      );
      await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
      expect(await screen.findByText("已將羽球場A改為維修中，取消 2 筆預約並通知會員")).toBeTruthy();
      const keys = spy.mock.calls.map((c) => JSON.stringify((c[0] as { queryKey: unknown }).queryKey));
      for (const k of [["venues"], ["booking"], ["pricing", "venues"], ["ticket-types"], ["reservations"], ["member-reservations"], ["payments"]]) {
        expect(keys).toContain(JSON.stringify(k));
      }
    });

    it("沒有受影響預約：直接改狀態成功，相關快取（含票種）同樣失效", async () => {
      const spy = setupWithClient();
      vi.mocked(api.PATCH).mockResolvedValueOnce(res(200, closed) as never);
      fireEvent.click(await screen.findByRole("button", { name: "改為維修中：羽球場A" }));
      fireEvent.click(await screen.findByRole("button", { name: "確認改為維修中" }));
      await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
      const keys = spy.mock.calls.map((c) => JSON.stringify((c[0] as { queryKey: unknown }).queryKey));
      for (const k of [["venues"], ["booking"], ["pricing", "venues"], ["ticket-types"], ["reservations"], ["member-reservations"], ["payments"]]) {
        expect(keys).toContain(JSON.stringify(k));
      }
    });

    it("送出中：執行鈕停用、文字「處理中…」", async () => {
      setupWithClient();
      await openList();
      let release: (v: unknown) => void = () => undefined;
      vi.mocked(api.PATCH).mockReturnValueOnce(new Promise((r) => (release = r)) as never);
      fireEvent.click(screen.getByRole("button", { name: "確認改為維修中" }));
      const busy = await screen.findByRole("button", { name: "處理中…" });
      expect((busy as HTMLButtonElement).disabled).toBe(true);
      release(res(200, closed));
      await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    });

    it("確認時後端回新清單（預約有變動）：就地更新清單並提示重新確認，不關閉、不顯示成功", async () => {
      setupWithClient();
      await openList();
      const newer = { reservations: [resv(2, "confirmed", "李小華", "M000002", 300), resv(3, "confirmed", "陳大同", "M000003", 500)], refund_total: 800 };
      vi.mocked(api.PATCH).mockResolvedValueOnce(conflict(newer) as never);
      fireEvent.click(screen.getByRole("button", { name: "確認改為維修中" }));
      const alert = await screen.findByRole("alert");
      expect(alert.textContent).toBe("受影響的預約有變動，請重新確認");
      const items = within(screen.getByRole("list", { name: "受影響的預約" })).getAllByRole("listitem");
      expect(items).toHaveLength(2);
      expect(items[1].textContent).toContain("陳大同（M000003）");
      expect(screen.getByRole("alertdialog").textContent).toContain("退款總額 NT$ 800");
      // 再按一次，送出的是新清單
      vi.mocked(api.PATCH).mockResolvedValueOnce(res(200, closed) as never);
      fireEvent.click(screen.getByRole("button", { name: "確認改為維修中" }));
      await waitFor(() =>
        expect(api.PATCH).toHaveBeenLastCalledWith("/api/v1/venues/{venue_id}", {
          params: { path: { venue_id: 1 } },
          body: { status: "maintenance", confirm: true, seen_reservations: [{ id: 2, status: "confirmed" }, { id: 3, status: "confirmed" }] },
        }),
      );
    });

    it("確認時被拒絕（非清單變動）：對話保持開啟、清單保留、就地顯示錯誤", async () => {
      setupWithClient();
      await openList();
      vi.mocked(api.PATCH).mockResolvedValueOnce(fail(422, "NO_PAYMENT_TO_REFUND") as never);
      fireEvent.click(screen.getByRole("button", { name: "確認改為維修中" }));
      const alert = await screen.findByRole("alert");
      expect(alert.textContent).not.toContain("有變動");
      expect(screen.getByRole("alertdialog")).toBeTruthy();
      expect(screen.getByRole("list", { name: "受影響的預約" })).toBeTruthy();
      expect((screen.getByRole("button", { name: "確認改為維修中" }) as HTMLButtonElement).disabled).toBe(false);
    });

    it("返回：不送出確認、不關閉以外的任何動作；停用的按鈕名稱為「確認停用」", async () => {
      setupWithClient();
      vi.mocked(api.PATCH).mockResolvedValueOnce(conflict(list2) as never);
      fireEvent.click(await screen.findByRole("button", { name: "改為停用：羽球場A" }));
      fireEvent.click(await screen.findByRole("button", { name: "確認停用" }));
      await screen.findByRole("list", { name: "受影響的預約" });
      expect(screen.getByRole("button", { name: "確認停用" })).toBeTruthy();
      fireEvent.click(screen.getByRole("button", { name: "返回" }));
      await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
      expect(api.PATCH).toHaveBeenCalledTimes(1);
    });
  });

  it("新增場地：缺欄位不送出；既有類型可選，也可輸入新類型", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "新增場地" }));
    const form = await screen.findByRole("form", { name: "新增場地" });
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    expect(await within(form).findByText("請填寫場地名稱")).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();

    // 類型 combobox：既有類型（由清單去重）可選
    fireEvent.click(within(form).getByRole("combobox", { name: "場地類型" }));
    expect(await screen.findByRole("option", { name: "羽球場" })).toBeTruthy();
    expect(screen.getByRole("option", { name: "健身房" })).toBeTruthy();
    // 輸入新類型（含全形空白）→ 出現「新增『游泳池』」
    fireEvent.change(screen.getByPlaceholderText("搜尋或輸入新類型"), { target: { value: "游泳池　" } });
    fireEvent.click(await screen.findByText("新增「游泳池」"));
    expect(within(form).getByRole("combobox", { name: "場地類型" }).textContent).toContain("游泳池");
  });

  it("輸入的類型與既有類型僅差空白時，不再提供新增選項", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "新增場地" }));
    const form = await screen.findByRole("form", { name: "新增場地" });
    fireEvent.click(within(form).getByRole("combobox", { name: "場地類型" }));
    fireEvent.change(await screen.findByPlaceholderText("搜尋或輸入新類型"), { target: { value: "羽球場 " } });
    expect(screen.queryByText(/新增「/)).toBeNull();
  });

  it("新增成功送出正規化後的資料", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(res(201, venue(9, "游泳池", "游泳池", "entry")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "新增場地" }));
    const form = await screen.findByRole("form", { name: "新增場地" });
    fireEvent.change(within(form).getByLabelText("場地名稱"), { target: { value: " 游泳池 " } });
    fireEvent.change(within(form).getByLabelText("容量"), { target: { value: "40" } });
    fireEvent.click(within(form).getByRole("combobox", { name: "場地類型" }));
    fireEvent.change(await screen.findByPlaceholderText("搜尋或輸入新類型"), { target: { value: "游泳池 " } });
    fireEvent.click(await screen.findByText("新增「游泳池」"));
    fireEvent.keyDown(within(form).getByRole("combobox", { name: "使用方式" }), { key: "Enter" });
    fireEvent.click(await screen.findByRole("option", { name: "入場制" }));
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/v1/venues", {
        body: { name: "游泳池", venue_type: "游泳池", usage_mode: "entry", capacity: 40, open_time: "08:00", close_time: "22:00", status: "open" },
      }),
    );
  });

  it("清單 403 顯示中文錯誤", async () => {
    vi.mocked(api.GET).mockImplementation((async (path: string) =>
      path === "/api/v1/auth/me" ? res(200, admin) : fail(403, "FORBIDDEN")) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <AuthProvider>
            <VenuesPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect((await screen.findByRole("alert")).textContent).toContain("您沒有權限執行此操作");
  });
});
