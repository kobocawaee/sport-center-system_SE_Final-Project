// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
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
  it("目前只有「付款紀錄」一個分頁，分頁列有 aria-label", async () => {
    setup(member, res(200, { items: [], total: 0, limit: 20, offset: 0 }));
    expect(await screen.findByRole("tablist", { name: "我的紀錄分頁" })).toBeTruthy();
    expect(screen.getAllByRole("tab").map((t) => t.textContent)).toEqual(["付款紀錄"]);
    expect(RECORD_TABS.map((t) => t.value)).toEqual(["payments"]);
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
