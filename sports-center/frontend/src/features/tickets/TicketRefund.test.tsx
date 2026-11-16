// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import MyTicketsTab from "./MyTicketsTab";
import { feePercent } from "./TicketRefundDialog";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const err = (status: number, code: string) => res(status, undefined, { error: { code, message: "x", details: {} } });
const ticket = (id: number, over: object = {}) => ({
  id, ticket_name: "10 次計次卡", kind: "punch_card", venue_id: 1, venue_name: "健身房", total_uses: 10, remaining_uses: 5,
  start_date: "2026-11-04", end_date: "2026-12-04", effective_status: "active", refundable: true, ...over,
});
const preview = (over: object = {}) => ({
  source_type: "member_ticket", item_name: "10 次計次卡", paid_amount: 1000, refundable_amount: 450, basis: "punch_card",
  refund_deadline: null, remaining_uses: 5, total_uses: 10, fee_rate: "0.10", ...over,
});

type Handlers = { tickets?: () => unknown; preview?: () => unknown; refund?: () => unknown };
function mock(h: Handlers) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, { kind: "member", id: 1, role: null, permissions: ["buy_ticket", "request_refund"] });
    if (path === "/api/v1/payments/refund-preview") return h.preview?.() ?? res(200, preview());
    if (path === "/api/v1/member-tickets/me") return h.tickets?.() ?? res(200, [ticket(1)]);
    return res(200, []);
  }) as never);
  vi.mocked(api.POST).mockImplementation((async () => h.refund?.() ?? res(200, { source_type: "member_ticket", target: 1, refund_id: 9, refund_amount: 450 })) as never);
}
function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><AuthProvider><MyTicketsTab /></AuthProvider></MemoryRouter></QueryClientProvider>);
  return qc;
}
const ticketCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/member-tickets/me").length;
const previewCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/payments/refund-preview").length;
const refundBtn = () => screen.findByRole("button", { name: "申請退費：10 次計次卡 到期 2026/12/04" });

afterEach(() => { cleanup(); vi.resetAllMocks(); });

describe("會員端票券退費（Story 6.3）", () => {
  it("可退：開啟對話先試算，顯示可退金額與計算方式；確認後呼叫退費、關閉對話、Toast、清單重新查詢", async () => {
    let refunded = false;
    mock({
      tickets: () => res(200, [ticket(1, refunded ? { effective_status: "refunded", refundable: false } : {})]),
      refund: () => { refunded = true; return res(200, { source_type: "member_ticket", target: 1, refund_id: 9, refund_amount: 450 }); },
    });
    setup();
    const btn = await refundBtn(); // 清單載入完成後才記次數，初次載入不會被算成「重新查詢」
    const before = ticketCalls();
    fireEvent.click(btn);
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText("退費")).toBeTruthy();
    expect(await within(dialog).findByText("退費後可退回 NT$ 450")).toBeTruthy();
    expect(within(dialog).getByText("計算方式：付款 NT$ 1000 × 剩餘 5 ÷ 總次數 10 ×（1 − 手續費 10%）= NT$ 450")).toBeTruthy();
    expect(vi.mocked(api.GET)).toHaveBeenCalledWith("/api/v1/payments/refund-preview", { params: { query: { source_type: "member_ticket", target: 1 } } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認退費" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(vi.mocked(api.POST)).toHaveBeenCalledWith("/api/v1/payments/refund", { body: { source_type: "member_ticket", target: 1 } });
    expect(await screen.findByText("已完成退費")).toBeTruthy();
    await waitFor(() => expect(ticketCalls()).toBeGreaterThan(before));
  });

  it("單次票與月票全額退：計算方式寫「未使用過，全額退款」", async () => {
    mock({
      tickets: () => res(200, [ticket(1, { kind: "monthly", ticket_name: "30 天月票", total_uses: null, remaining_uses: null })]),
      preview: () => res(200, preview({ basis: "full", refundable_amount: 300, paid_amount: 300, remaining_uses: null, total_uses: null, fee_rate: null })),
    });
    setup();
    fireEvent.click(await screen.findByRole("button", { name: /申請退費：30 天月票/ }));
    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("退費後可退回 NT$ 300")).toBeTruthy();
    expect(within(dialog).getByText("計算方式：未使用過，全額退款")).toBeTruthy();
  });

  it("可退金額為 0：明確寫「可退金額 NT$ 0，退費後票券作廢」，仍可確認", async () => {
    mock({ preview: () => res(200, preview({ refundable_amount: 0, paid_amount: 1, remaining_uses: 1, total_uses: 3 })) });
    setup();
    fireEvent.click(await refundBtn());
    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("可退金額 NT$ 0，退費後票券作廢")).toBeTruthy();
    expect(within(dialog).queryByText(/退費後可退回/)).toBeNull();
    fireEvent.click(within(dialog).getByRole("button", { name: "確認退費" }));
    await waitFor(() => expect(vi.mocked(api.POST)).toHaveBeenCalled());
  });

  it("後端說不能退（refundable=false）：按鈕 aria-disabled、同格說明原因、點了不開對話也不試算", async () => {
    mock({ tickets: () => res(200, [ticket(1, { refundable: false, effective_status: "expired" })]) });
    setup();
    const btn = await refundBtn();
    expect(btn.getAttribute("aria-disabled")).toBe("true");
    expect(btn.hasAttribute("disabled")).toBe(false);
    expect(document.getElementById(btn.getAttribute("aria-describedby")!)?.textContent).toBe("這張票券目前無法退費");
    fireEvent.click(btn);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(previewCalls()).toBe(0);
  });

  it("前端只依 refundable：到期日與狀態看似可退，refundable=false 仍不可按", async () => {
    mock({ tickets: () => res(200, [ticket(1, { refundable: false, effective_status: "active", end_date: "2099-01-01" })]) });
    setup();
    expect((await screen.findByRole("button", { name: /申請退費/ })).getAttribute("aria-disabled")).toBe("true");
  });

  it("後端拒絕：對話保持開啟、就地 role=alert 顯示原因，並重新查詢清單；執行鈕可再按", async () => {
    mock({ refund: () => err(422, "TICKET_NOT_REFUNDABLE") });
    setup();
    const btn = await refundBtn(); // 清單載入完成後才記次數，初次載入不會被算成「重新查詢」
    const before = ticketCalls();
    fireEvent.click(btn);
    const dialog = await screen.findByRole("alertdialog");
    await within(dialog).findByText("退費後可退回 NT$ 450");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認退費" }));
    expect((await within(dialog).findByRole("alert")).textContent).toBe("這張票券目前無法退費");
    expect(screen.queryByRole("alertdialog")).toBeTruthy();
    expect(screen.queryByText("已完成退費")).toBeNull();
    await waitFor(() => expect(ticketCalls()).toBeGreaterThan(before));
    expect((within(dialog).getByRole("button", { name: "確認退費" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("月票已使用：試算就回 TICKET_USED_NOT_REFUNDABLE，對話顯示「已使用的月票不可退費」且不能確認", async () => {
    mock({ preview: () => err(422, "TICKET_USED_NOT_REFUNDABLE") });
    setup();
    const btn = await refundBtn();
    const before = ticketCalls();
    fireEvent.click(btn);
    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("已使用的月票不可退費")).toBeTruthy();
    expect((within(dialog).getByRole("button", { name: "確認退費" }) as HTMLButtonElement).disabled).toBe(true);
    await waitFor(() => expect(ticketCalls()).toBeGreaterThan(before)); // 試算就發現已不能退：清單狀態已過時，要重新查詢
  });

  it("試算回 TICKET_NOT_REFUNDABLE（別處已退費）：對話顯示原因、不能確認，並重新查詢清單", async () => {
    mock({ preview: () => err(422, "TICKET_NOT_REFUNDABLE") });
    setup();
    const btn = await refundBtn();
    const before = ticketCalls();
    fireEvent.click(btn);
    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("這張票券目前無法退費")).toBeTruthy();
    expect((within(dialog).getByRole("button", { name: "確認退費" }) as HTMLButtonElement).disabled).toBe(true);
    await waitFor(() => expect(ticketCalls()).toBeGreaterThan(before));
  });

  it("退費成功：本人票券清單與付款紀錄的快取都失效", async () => {
    mock({});
    const qc = setup();
    const spy = vi.spyOn(qc, "invalidateQueries");
    fireEvent.click(await refundBtn());
    const dialog = await screen.findByRole("alertdialog");
    await within(dialog).findByText("退費後可退回 NT$ 450");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認退費" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const keys = spy.mock.calls.map((c) => JSON.stringify((c[0] as { queryKey: unknown[] }).queryKey));
    expect(keys).toContain(JSON.stringify(["tickets", "me"]));
    expect(keys).toContain(JSON.stringify(["payments"]));
  });
});

describe("feePercent：手續費比例（0～1 的字串）轉百分比文字", () => {
  it("整數百分比與小數百分比，不出現浮點誤差", () => {
    expect(feePercent("0.10")).toBe("10");
    expect(feePercent("0.125")).toBe("12.5");
    expect(feePercent("0.07")).toBe("7");
    expect(feePercent("0")).toBe("0");
    expect(feePercent("1")).toBe("100");
    expect(feePercent(0.1)).toBe("10");
  });
});
