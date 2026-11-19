// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import RecordsPage from "./RecordsPage";
import { RECORD_TABS } from "./recordTabs";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const member: Me = { kind: "member", id: 1, role: null, permissions: ["view_own_payments"] };
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const row = (id: number, over = {}) => ({
  id, created_at: "2026-11-05T10:00:00+08:00", member_no: "M000001", member_name: "甲", source_type: "member_ticket",
  source_id: 7, type: "payment", method: "online_sim", amount: 1000, staff_name: null, ...over,
});

function setup(me: Me, list: unknown, url = "/m/records") {
  vi.mocked(api.GET).mockImplementation((async (path: string) => (path === "/api/v1/auth/me" ? res(200, me) : list)) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>
        <AuthProvider>
          <RecordsPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("我的紀錄頁", () => {
  it("僅有付款權限時只顯示「付款紀錄」分頁，分頁列有 aria-label", async () => {
    setup(member, res(200, { items: [], total: 0, limit: 20, offset: 0 }));
    expect(await screen.findByRole("tablist", { name: "我的紀錄分頁" })).toBeTruthy();
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["付款紀錄"]);
    expect(RECORD_TABS.map((t) => t.value)).toEqual(["reservations", "tickets", "courses", "payments", "violations"]);
  });

  it("同時有預約與付款權限：「場地預約」在前，預設開啟場地預約分頁", async () => {
    const both: Me = { kind: "member", id: 1, role: null, permissions: ["reserve", "view_own_payments"] };
    setup(both, res(200, []));
    expect(await screen.findByRole("tablist", { name: "我的紀錄分頁" })).toBeTruthy();
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["場地預約", "付款紀錄", "違規"]);
    expect(await screen.findByText("目前沒有場地預約")).toBeTruthy();
  });

  it("有 buy_ticket 開 ?tab=tickets：選中「票券與入場」分頁並顯示票券列（Story 5.10 AC1）", async () => {
    const buyer: Me = { kind: "member", id: 1, role: null, permissions: ["buy_ticket", "view_own_payments"] };
    const ticket = {
      id: 1, ticket_name: "健身房計次卡", kind: "punch_card", venue_id: 1, venue_name: "健身房",
      total_uses: 10, remaining_uses: 7, start_date: "2026-11-01", end_date: "2027-02-01", effective_status: "active",
    };
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return res(200, buyer);
      if (path === "/api/v1/member-tickets/me") return res(200, [ticket]);
      if (path === "/api/v1/entries/me") return res(200, []);
      return res(200, { items: [], total: 0, limit: 20, offset: 0 });
    }) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={["/m/records?tab=tickets"]}>
          <AuthProvider>
            <RecordsPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    const tab = await screen.findByRole("tab", { name: "票券與入場" });
    expect(tab.getAttribute("aria-selected")).toBe("true");
    const table = await screen.findByRole("table", { name: "票券列表" });
    expect(table.textContent).toContain("健身房計次卡");
    expect(table.textContent).toContain("2027/02/01");
  });

  it("沒有 buy_ticket 看不到「票券與入場」分頁", async () => {
    setup(member, res(200, { items: [], total: 0, limit: 20, offset: 0 }), "/m/records?tab=tickets");
    await screen.findByRole("tablist", { name: "我的紀錄分頁" });
    expect(screen.queryByRole("tab", { name: "票券與入場" })).toBeNull();
  });

  it("無付款紀錄顯示「尚無付款紀錄」", async () => {
    setup(member, res(200, { items: [], total: 0, limit: 20, offset: 0 }));
    expect(await screen.findByText("尚無付款紀錄")).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("有資料顯示表格；本人查詢不帶 member 參數；退款與方式以中文顯示", async () => {
    setup(member, res(200, { items: [row(2, { type: "refund", method: "counter", amount: 500 }), row(1)], total: 2, limit: 20, offset: 0 }));
    const table = await screen.findByRole("table", { name: "付款紀錄列表" });
    expect(table.textContent).toContain("退款");
    expect(table.textContent).toContain("櫃台現場付款");
    expect(table.textContent).toContain("會員票券 #7");
    expect(table.textContent).toContain("NT$ 1,000");
    expect(table.textContent).not.toContain("經手員工");
    const call = vi.mocked(api.GET).mock.calls.find((c) => c[0] === "/api/v1/payments") as unknown as [string, { params: { query: Record<string, unknown> } }];
    expect(call[1].params.query).toEqual({ limit: 20, offset: 0 });
  });

  it("會員版欄序為「時間、類型、來源、金額、方式」，內容區沒有重複的「付款紀錄」標題", async () => {
    setup(member, res(200, { items: [row(1)], total: 1, limit: 20, offset: 0 }));
    const table = await screen.findByRole("table", { name: "付款紀錄列表" });
    expect(Array.from(table.querySelectorAll("th")).map((th) => th.textContent)).toEqual(["時間", "類型", "來源", "金額", "方式"]);
    expect(screen.queryByRole("heading", { name: "付款紀錄" })).toBeNull();
  });

  it("會員分頁：total>20 時下一頁以 offset 20 查詢、上一頁回到 offset 0", async () => {
    const items = Array.from({ length: 20 }, (_, i) => row(i + 1));
    vi.mocked(api.GET).mockImplementation((async (path: string, opts?: { params: { query: { offset: number } } }) => {
      if (path === "/api/v1/auth/me") return res(200, member);
      return opts!.params.query.offset === 20
        ? res(200, { items: [row(21)], total: 21, limit: 20, offset: 20 })
        : res(200, { items, total: 21, limit: 20, offset: 0 });
    }) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={["/m/records"]}>
          <AuthProvider>
            <RecordsPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await screen.findByRole("table");
    fireEvent.click(screen.getByRole("button", { name: "下一頁" }));
    expect(await screen.findByText("共 21 筆，第 21–21 筆")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "上一頁" }));
    expect(await screen.findByText("共 21 筆，第 1–20 筆")).toBeTruthy();
    const offsets = (vi.mocked(api.GET).mock.calls as unknown as [string, { params: { query: { offset: number } } }][])
      .filter((c) => c[0] === "/api/v1/payments")
      .map((c) => c[1].params.query.offset);
    expect(offsets).toContain(20);
    expect(offsets.at(-1)).toBe(0);
  });

  it("session 失效（UNAUTHENTICATED）：呼叫登出，不顯示錯誤訊息", async () => {
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    setup(member, res(401, undefined, { error: { code: "UNAUTHENTICATED", message: "x", details: {} } }));
    await waitFor(() => expect(vi.mocked(api.POST).mock.calls.some((c) => c[0] === "/api/v1/auth/logout")).toBe(true));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("未知的 ?tab= 退回第一個分頁", async () => {
    setup(member, res(200, { items: [], total: 0, limit: 20, offset: 0 }), "/m/records?tab=nope");
    expect(await screen.findByText("尚無付款紀錄")).toBeTruthy();
    expect(screen.getByRole("tab", { name: "付款紀錄" }).getAttribute("aria-selected")).toBe("true");
  });

  it("載入失敗依 code 顯示訊息", async () => {
    setup(member, res(500, undefined, { error: { code: "INTERNAL_ERROR", message: "x", details: {} } }));
    expect((await screen.findByRole("alert")).textContent).toContain("系統發生錯誤");
  });

  it("沒有任何可見分頁的身分看到提示、不呼叫付款 API", async () => {
    setup({ kind: "member", id: 1, role: null, permissions: [] }, res(200, {}));
    expect(await screen.findByText("目前沒有可檢視的紀錄")).toBeTruthy();
    expect(vi.mocked(api.GET).mock.calls.some((c) => c[0] === "/api/v1/payments")).toBe(false);
  });
});
