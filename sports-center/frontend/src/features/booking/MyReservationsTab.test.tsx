// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import PendingPaymentPanel from "./PendingPaymentPanel";
import MyReservationsTab from "./MyReservationsTab";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const NOW = "2026-11-05T10:00:00+08:00";
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const base = { venue: { id: 1, name: "羽球場A" }, use_date: "2026-11-06", amount_payable: 200, cancel_reason: null, payment_deadline: null, server_now: null, checkin_window_minutes: null };
const row = (id: number, status: string, hour: number, extra: object = {}) => ({
  ...base, id, status, start_at: `2026-11-06T${String(hour).padStart(2, "0")}:00:00+08:00`, end_at: `2026-11-06T${String(hour + 1).padStart(2, "0")}:00:00+08:00`, ...extra,
});
const pending = (id: number, hour: number, deadline: string) => row(id, "pending_payment", hour, { payment_deadline: deadline, server_now: NOW });

function mock(list: unknown[]) {
  vi.mocked(api.GET).mockImplementation((async (path: string) =>
    path === "/api/v1/auth/me" ? res(200, { kind: "member", id: 1, role: null, permissions: ["reserve"] })
      : path === "/api/v1/enrollments/me" ? res(200, []) : res(200, list)) as never);
}
function setup(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><AuthProvider>{ui}</AuthProvider></MemoryRouter></QueryClientProvider>);
  return qc;
}
const listCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/reservations/me").length;
/** 第 n 次呼叫回 lists[n]；超過則回最後一個 */
function mockSeq(...lists: unknown[][]) {
  let n = 0;
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, { kind: "member", id: 1, role: null, permissions: ["reserve"] });
    if (path === "/api/v1/enrollments/me") return res(200, []);
    return res(200, lists[Math.min(n++, lists.length - 1)]);
  }) as never);
}

afterEach(() => { cleanup(); vi.resetAllMocks(); vi.useRealTimers(); });

describe("MyReservationsTab", () => {
  it("空狀態：提示文字與「預約場地」按鈕", async () => {
    mock([]);
    setup(<MyReservationsTab />);
    expect(await screen.findByText("目前沒有場地預約")).toBeTruthy();
    expect(screen.getByRole("link", { name: "預約場地" }).getAttribute("href")).toBe("/m/venues");
  });

  it("待繳費列：期限句、剩餘時間與前往付款（回跳預約分頁）", async () => {
    mock([pending(1, 9, "2026-11-05T14:00:30+08:00")]);
    setup(<MyReservationsTab />);
    expect(await screen.findByText(/前完成繳費/)).toBeTruthy();
    expect(screen.getByText("11/05 14:00")).toBeTruthy();
    expect(screen.getByText(/剩約 4 小時/)).toBeTruthy();
    const href = screen.getByRole("link", { name: /前往付款/ }).getAttribute("href")!;
    expect(href).toBe(`/pay?source_type=reservation&target=1&return_to=${encodeURIComponent("/m/records?tab=reservations")}`);
  });

  it("待繳費已逾期：顯示已逾期與主訊息，沒有前往付款", async () => {
    mock([pending(1, 9, "2026-11-05T09:00:00+08:00")]);
    setup(<MyReservationsTab />);
    expect(await screen.findByText("已超過繳費期限，無法付款")).toBeTruthy();
    expect(screen.getByText(/已逾期/)).toBeTruthy();
    expect(screen.queryByRole("link", { name: /前往付款/ })).toBeNull();
  });

  it("逾期與否依系統時間（server_now）而非瀏覽器時間：快轉後重新查詢即逾期", async () => {
    mock([{ ...pending(1, 9, "2026-11-05T14:00:00+08:00"), server_now: "2026-11-05T15:00:00+08:00" }]);
    setup(<MyReservationsTab />);
    expect(await screen.findByText("已超過繳費期限，無法付款")).toBeTruthy();
  });

  it("逾期後重新取得：後端已取消 → 改顯示已取消（只重取一次）", async () => {
    mockSeq([pending(1, 9, "2026-11-05T09:00:00+08:00")], [row(1, "cancelled", 9, { cancel_reason: "payment_timeout" })]);
    setup(<MyReservationsTab />);
    expect(await screen.findByText("已取消（逾時未繳費）")).toBeTruthy();
    expect(screen.queryByText("已超過繳費期限，無法付款")).toBeNull();
    expect(listCalls()).toBe(2);
  });

  it("逾期後重新取得：仍為待繳費 → 維持已逾期＋主訊息，且不再重查", async () => {
    mockSeq([pending(1, 9, "2026-11-05T09:00:00+08:00")]);
    setup(<MyReservationsTab />);
    expect(await screen.findByText("已超過繳費期限，無法付款")).toBeTruthy();
    await vi.waitFor(() => expect(listCalls()).toBe(2));
    await new Promise((r) => setTimeout(r, 100));
    expect(listCalls()).toBe(2);
    expect(screen.getByText(/已逾期/)).toBeTruthy();
  });

  it("ClockPanel 快轉後（重新查詢，server_now 變晚）判定逾期 → 再重新取得一次，改顯示已取消", async () => {
    const early = { ...pending(1, 9, "2026-11-05T14:00:00+08:00"), server_now: "2026-11-05T10:00:00+08:00" };
    const late = { ...early, server_now: "2026-11-05T15:00:00+08:00" };
    mockSeq([early], [late], [row(1, "cancelled", 9, { cancel_reason: "payment_timeout" })]);
    const qc = setup(<MyReservationsTab />);
    expect(await screen.findByRole("link", { name: /前往付款/ })).toBeTruthy();
    expect(listCalls()).toBe(1);
    await act(async () => { await qc.invalidateQueries(); }); // ClockPanel 快轉後的作法
    expect(await screen.findByText("已取消（逾時未繳費）")).toBeTruthy();
    expect(listCalls()).toBe(3);
  });

  it("頁面開著時期限跨過：每 30 秒重算，改顯示已逾期並重新取得一次", async () => {
    vi.useFakeTimers({ toFake: ["setInterval", "clearInterval", "Date"] });
    vi.setSystemTime(new Date(NOW));
    const first = pending(1, 9, "2026-11-05T10:01:30+08:00");
    mockSeq([first], [{ ...first, server_now: "2026-11-05T10:02:00+08:00" }]); // 重新取得時，伺服器時間已前進
    setup(<MyReservationsTab />);
    expect(await screen.findByRole("link", { name: /前往付款/ })).toBeTruthy();
    expect(listCalls()).toBe(1);
    await act(async () => { vi.advanceTimersByTime(120_000); });
    expect(await screen.findByText("已超過繳費期限，無法付款")).toBeTruthy();
    expect(screen.queryByRole("link", { name: /前往付款/ })).toBeNull();
    await vi.waitFor(() => expect(listCalls()).toBe(2));
  });

  it("文案：前往付款 aria-label、金額「NT$ ‹金額›」", async () => {
    mock([pending(1, 19, "2026-11-05T22:00:00+08:00")]);
    setup(<MyReservationsTab />);
    const link = await screen.findByRole("link", { name: "前往付款：羽球場A 11/06（五）19:00–20:00" });
    expect(link.textContent).toBe("前往付款");
    expect(screen.getByText("NT$ 200")).toBeTruthy();
  });

  it("已確認列附點交說明（分鐘數取自後端）；已取消顯示原因", async () => {
    mock([
      row(2, "confirmed", 10, { checkin_window_minutes: 20 }),
      row(3, "cancelled", 11, { cancel_reason: "payment_timeout" }),
      row(4, "in_use", 12),
      row(5, "completed", 13),
    ]);
    setup(<MyReservationsTab />);
    expect(await screen.findByText(/開始前 20 分鐘起、開始後 20 分鐘內/)).toBeTruthy();
    expect(screen.getByText(/開始後 20 分鐘仍未點交.*違規點數 1 點/)).toBeTruthy();
    expect(screen.getByText("已取消（逾時未繳費）")).toBeTruthy();
    expect(screen.getByText("使用中")).toBeTruthy();
    expect(screen.getByText("已完成")).toBeTruthy();
  });
});

describe("PendingPaymentPanel（首頁）", () => {
  it("沒有待繳費時整區不顯示", async () => {
    mock([row(2, "confirmed", 10)]);
    setup(<PendingPaymentPanel />);
    await vi.waitFor(() => expect(api.GET).toHaveBeenCalledWith("/api/v1/reservations/me"));
    expect(screen.queryByRole("heading", { name: /待繳費/ })).toBeNull();
  });

  it("依期限近→遠最多 3 列，超過顯示查看全部（N）", async () => {
    mock([
      pending(1, 9, "2026-11-05T20:00:00+08:00"),
      pending(2, 10, "2026-11-05T12:00:00+08:00"),
      pending(3, 11, "2026-11-05T16:00:00+08:00"),
      pending(4, 12, "2026-11-05T22:00:00+08:00"),
    ]);
    setup(<PendingPaymentPanel />);
    const region = await screen.findByRole("region", { name: /待繳費/ });
    expect(within(region).getByText("共 4 項")).toBeTruthy();
    const items = within(region).getAllByRole("listitem");
    expect(items).toHaveLength(3);
    expect(items[0].textContent).toContain("10:00–11:00");
    expect(items[1].textContent).toContain("11:00–12:00");
    expect(items[2].textContent).toContain("09:00–10:00");
    expect(within(region).getByRole("link", { name: "查看全部（4）" }).getAttribute("href")).toBe("/m/records?tab=reservations");
  });
});
