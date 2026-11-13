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
