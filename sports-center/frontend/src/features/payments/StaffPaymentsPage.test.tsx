// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import StaffPaymentsPage from "./StaffPaymentsPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const staff: Me = { kind: "staff", id: 2, role: "front_desk", permissions: ["view_all_payments"] };
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const row = (id: number, over = {}) => ({
  id, created_at: "2026-11-05T10:00:00+08:00", member_no: "M000001", member_name: "甲", source_type: "member_ticket",
  source_id: id, type: "payment", method: "online_sim", amount: 1000, staff_name: null, ...over,
});
const page = (items: unknown[], total = items.length, offset = 0) => res(200, { items, total, limit: 20, offset });

type Query = Record<string, unknown>;
const queries = () =>
  (vi.mocked(api.GET).mock.calls as unknown as [string, { params: { query: Query } }][])
    .filter((c) => c[0] === "/api/v1/payments")
    .map((c) => c[1].params.query);

function setup(impl: (query: Query) => unknown) {
  vi.mocked(api.GET).mockImplementation((async (path: string, opts?: { params: { query: Query } }) =>
    path === "/api/v1/auth/me" ? res(200, staff) : impl(opts!.params.query)) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <StaffPaymentsPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("員工付款查詢頁", () => {
  it("表格含會員與經手員工；沒有經手員工的欄位為空白", async () => {
    setup(() => page([row(2, { method: "counter", staff_name: "雅婷" }), row(1)]));
    const table = await screen.findByRole("table", { name: "付款紀錄列表" });
    const rows = table.querySelectorAll("tbody tr");
    expect(rows).toHaveLength(2);
    expect(rows[0].textContent).toContain("甲（M000001）");
    expect(rows[0].textContent).toContain("雅婷");
    const cells = rows[1].querySelectorAll("td");
    expect(cells[cells.length - 1].textContent).toBe(""); // 經手員工：無則空白
    expect(screen.getByText("共 2 筆，第 1–2 筆")).toBeTruthy();
  });

  it("無結果顯示「查無資料」與調整篩選建議", async () => {
    setup(() => page([]));
    expect(await screen.findByText("查無資料")).toBeTruthy();
    expect(screen.getByText(/請放寬篩選條件/)).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("送出篩選：會員編號轉大寫、日期帶入查詢，並回到第一頁", async () => {
    setup(() => page([row(1)]));
    await screen.findByRole("table");
    fireEvent.change(screen.getByLabelText("會員編號"), { target: { value: " m000002 " } });
    fireEvent.change(screen.getByLabelText("起日"), { target: { value: "2026-11-05" } });
    fireEvent.change(screen.getByLabelText("迄日"), { target: { value: "2026-11-06" } });
    fireEvent.click(screen.getByRole("button", { name: "查詢" }));
    await waitFor(() =>
      expect(queries().at(-1)).toEqual({ member: "M000002", date_from: "2026-11-05", date_to: "2026-11-06", limit: 20, offset: 0 }),
    );
  });

  it("會員編號格式錯誤或起日晚於迄日：就地顯示錯誤、不送出查詢", async () => {
    setup(() => page([row(1)]));
    await screen.findByRole("table");
    const before = queries().length;
    fireEvent.change(screen.getByLabelText("會員編號"), { target: { value: "abc" } });
    fireEvent.click(screen.getByRole("button", { name: "查詢" }));
    expect((await screen.findByRole("alert")).textContent).toContain("M 加 6 位數字");
    fireEvent.change(screen.getByLabelText("會員編號"), { target: { value: "" } });
    fireEvent.change(screen.getByLabelText("起日"), { target: { value: "2026-11-06" } });
    fireEvent.change(screen.getByLabelText("迄日"), { target: { value: "2026-11-05" } });
    fireEvent.click(screen.getByRole("button", { name: "查詢" }));
    expect((await screen.findByRole("alert")).textContent).toContain("起日不可晚於迄日");
    expect(queries().length).toBe(before);
  });

  it("分頁：下一頁以 offset 20 查詢；第一頁的「上一頁」停用", async () => {
    setup((q) => (q.offset === 20 ? page([row(21)], 21, 20) : page(Array.from({ length: 20 }, (_, i) => row(i + 1)), 21)));
    await screen.findByRole("table");
    expect((screen.getByRole("button", { name: "上一頁" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("button", { name: "下一頁" }));
    expect(await screen.findByText("共 21 筆，第 21–21 筆")).toBeTruthy();
    expect(queries().at(-1)).toMatchObject({ offset: 20 });
    expect((screen.getByRole("button", { name: "下一頁" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("分頁：到第二頁後按「上一頁」以 offset 0 查詢並回到第一頁", async () => {
    setup((q) => (q.offset === 20 ? page([row(21)], 21, 20) : page(Array.from({ length: 20 }, (_, i) => row(i + 1)), 21)));
    await screen.findByRole("table");
    fireEvent.click(screen.getByRole("button", { name: "下一頁" }));
    expect(await screen.findByText("共 21 筆，第 21–21 筆")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "上一頁" }));
    expect(await screen.findByText("共 21 筆，第 1–20 筆")).toBeTruthy();
    expect(queries().at(-1)).toMatchObject({ offset: 0 });
  });

  it("換頁載入中保留舊表格與分頁按鈕（不卸載，焦點不遺失）", async () => {
    let release: (v: unknown) => void = () => undefined;
    setup((q) =>
      q.offset === 20
        ? new Promise((r) => (release = r))
        : page(Array.from({ length: 20 }, (_, i) => row(i + 1)), 21),
    );
    await screen.findByRole("table");
    const next = screen.getByRole("button", { name: "下一頁" });
    next.focus();
    fireEvent.click(next);
    await waitFor(() => expect(queries().at(-1)).toMatchObject({ offset: 20 }));
    expect(screen.getByRole("table")).toBeTruthy();
    expect(document.activeElement).toBe(next);
    release(page([row(21)], 21, 20));
    expect(await screen.findByText("共 21 筆，第 21–21 筆")).toBeTruthy();
  });

  it("「清除篩選」清空欄位、回到第一頁並以無篩選重新查詢", async () => {
    setup(() => page([row(1)]));
    await screen.findByRole("table");
    fireEvent.change(screen.getByLabelText("會員編號"), { target: { value: "M000002" } });
    fireEvent.change(screen.getByLabelText("起日"), { target: { value: "2026-11-05" } });
    fireEvent.click(screen.getByRole("button", { name: "查詢" }));
    await waitFor(() => expect(queries().at(-1)).toMatchObject({ member: "M000002", date_from: "2026-11-05" }));
    fireEvent.click(screen.getByRole("button", { name: "清除篩選" }));
    await waitFor(() => expect(queries().at(-1)).toEqual({ limit: 20, offset: 0 }));
    expect((screen.getByLabelText("會員編號") as HTMLInputElement).value).toBe("");
    expect((screen.getByLabelText("起日") as HTMLInputElement).value).toBe("");
  });

  it("錯誤依 code 顯示（含 403）", async () => {
    setup(() => res(403, undefined, { error: { code: "FORBIDDEN", message: "x", details: {} } }));
    expect((await screen.findByRole("alert")).textContent).toContain("您沒有權限執行此操作");
  });
});
