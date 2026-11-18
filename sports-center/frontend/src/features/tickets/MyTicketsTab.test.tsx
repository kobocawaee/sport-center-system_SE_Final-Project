// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import MyTicketsTab from "./MyTicketsTab";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const ticket = (id: number, over: object = {}) => ({
  id, ticket_name: "10 次計次卡", kind: "punch_card", venue_id: 1, venue_name: "健身房", total_uses: 10, remaining_uses: 7,
  start_date: "2026-11-04", end_date: "2026-12-04", effective_status: "active", refundable: true, ...over,
});

let tickets: unknown = res(200, []);
let entries: unknown = res(200, []);
function setup() {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, { kind: "member", id: 1, role: null, permissions: ["buy_ticket"] });
    return path === "/api/v1/member-tickets/me" ? tickets : entries;
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <MyTicketsTab />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
  tickets = res(200, []);
  entries = res(200, []);
});

describe("MyTicketsTab（票券與入場）", () => {
  it("空狀態：「還沒有票券」與「購買票券」連結、「尚無入場紀錄」", async () => {
    setup();
    expect(await screen.findByText("還沒有票券")).toBeTruthy();
    expect(screen.getByRole("link", { name: "購買票券" }).getAttribute("href")).toBe("/m/tickets");
    expect(await screen.findByText("尚無入場紀錄")).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("票券表：小標、表頭、月票「不限」、日期格式", async () => {
    tickets = res(200, [ticket(1), ticket(2, { ticket_name: "30 天月票", kind: "monthly", total_uses: null, remaining_uses: null, end_date: "2026-12-20" })]);
    setup();
    const table = await screen.findByRole("table", { name: "票券列表" });
    expect(screen.getByRole("heading", { name: "票券", level: 2 })).toBeTruthy();
    expect(Array.from(table.querySelectorAll("th")).map((th) => th.textContent)).toEqual(["票種", "剩餘次數", "啟用日", "到期日", "狀態", "操作"]);
    const [a, b] = within(table).getAllByRole("row").slice(1).map((r) => Array.from(r.querySelectorAll("td")).map((td) => td.textContent));
    expect(a).toEqual(["10 次計次卡", "7", "2026/11/04", "2026/12/04", "有效", "申請退費"]);
    expect(b).toEqual(["30 天月票", "不限", "2026/11/04", "2026/12/20", "有效", "申請退費"]);
  });

  it.each([
    ["expired", "失效已過期"],
    ["exhausted", "失效次數用完"],
    ["refunded", "已退費"],
  ])("狀態 %s 直接對應後端 effective_status，徽章與副標：%s", async (status, text) => {
    // 日期與次數刻意與狀態矛盾：證明前端不自行判斷
    tickets = res(200, [ticket(1, { effective_status: status, remaining_uses: 7, end_date: "2099-01-01" })]);
    setup();
    const table = await screen.findByRole("table", { name: "票券列表" });
    const cell = within(table).getAllByRole("row")[1].querySelectorAll("td")[4];
    expect(cell.textContent).toBe(text);
  });

  it("入場紀錄表：表頭、離場時間未離場顯示「—」", async () => {
    tickets = res(200, [ticket(1)]);
    entries = res(200, [
      { id: 2, venue_id: 1, venue_name: "健身房", entry_at: "2026-11-05T10:00:00+08:00", exit_at: null },
      { id: 1, venue_id: 2, venue_name: "泳池", entry_at: "2026-11-04T09:00:00+08:00", exit_at: "2026-11-04T10:30:00+08:00" },
    ]);
    setup();
    const table = await screen.findByRole("table", { name: "最近入場紀錄" });
    expect(screen.getByRole("heading", { name: "最近入場紀錄", level: 2 })).toBeTruthy();
    expect(Array.from(table.querySelectorAll("th")).map((th) => th.textContent)).toEqual(["場地", "入場時間", "離場時間"]);
    const rows = within(table).getAllByRole("row").slice(1).map((r) => Array.from(r.querySelectorAll("td")).map((td) => td.textContent));
    expect(rows[0][0]).toBe("健身房");
    expect(rows[0][2]).toBe("—");
    expect(rows[1][2]).not.toBe("—");
    const call = vi.mocked(api.GET).mock.calls.find((c) => c[0] === "/api/v1/entries/me") as unknown as [string, { params: { query: { limit: number } } }];
    expect(call[1].params.query.limit).toBe(10);
  });

  it("載入失敗顯示錯誤訊息", async () => {
    tickets = res(500, undefined, { error: { code: "INTERNAL_ERROR", message: "x", details: {} } });
    setup();
    expect(await screen.findByRole("alert")).toBeTruthy();
  });
});
