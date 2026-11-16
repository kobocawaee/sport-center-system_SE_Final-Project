// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import MyReservationsTab from "./MyReservationsTab";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const err = (status: number, code: string) => res(status, undefined, { error: { code, message: "x", details: {} } });
const row = (id: number, status: string, hour: number, extra: object = {}) => ({
  id, status, venue: { id: 1, name: "羽球場A" }, use_date: "2026-11-07", amount_payable: 200, cancel_reason: null,
  payment_deadline: null, server_now: null, checkin_window_minutes: null, cancellable: true,
  start_at: `2026-11-07T${String(hour).padStart(2, "0")}:00:00+08:00`, end_at: `2026-11-07T${String(hour + 1).padStart(2, "0")}:00:00+08:00`, ...extra,
});
const preview = (extra: object = {}) => ({
  source_type: "reservation", item_name: "羽球場A 11/07 14:00–15:00", paid_amount: 200, refundable_amount: 200, basis: "full",
  refund_deadline: "2026-11-07T00:00:00+08:00", ...extra,
});

type Handlers = { list?: () => unknown; preview?: () => unknown; cancel?: () => unknown };
function mock(h: Handlers) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, { kind: "member", id: 1, role: null, permissions: ["reserve"] });
    if (path === "/api/v1/payments/refund-preview") return h.preview?.() ?? res(200, preview());
    return h.list?.() ?? res(200, []);
  }) as never);
  vi.mocked(api.POST).mockImplementation((async () => h.cancel?.() ?? res(200, { id: 1, status: "cancelled", cancel_reason: "member_cancelled", refund_amount: 200 })) as never);
}
function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><AuthProvider><MyReservationsTab /></AuthProvider></MemoryRouter></QueryClientProvider>);
  return qc;
}
const listCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/reservations/me").length;
const previewCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/payments/refund-preview").length;
const cancelBtn = () => screen.findByRole("button", { name: "取消預約：羽球場A 11/07 14:00–15:00" });

afterEach(() => { cleanup(); vi.resetAllMocks(); });

describe("會員端取消預約（Story 6.2）", () => {
  it("可取消：開啟對話先試算，顯示固定句式與依據行；確認後 Toast、清單重新查詢", async () => {
    let cancelled = false;
    mock({ list: () => res(200, [row(1, "confirmed", 14, { cancellable: !cancelled })]), cancel: () => { cancelled = true; return res(200, { id: 1, status: "cancelled", cancel_reason: "member_cancelled", refund_amount: 200 }); } });
    setup();
    const btn = await cancelBtn();
    expect(btn.getAttribute("aria-disabled")).toBe("false");
    const before = listCalls();
    fireEvent.click(btn);
    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("取消後可退回 NT$ 200")).toBeTruthy();
    expect(within(dialog).getByText("在 11/07 00:00 前取消，全額退款")).toBeTruthy();
    expect(within(dialog).getByText("NT$ 200")).toBeTruthy();
    expect(vi.mocked(api.GET)).toHaveBeenCalledWith("/api/v1/payments/refund-preview", { params: { query: { source_type: "reservation", target: 1 } } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認取消預約" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(vi.mocked(api.POST)).toHaveBeenCalledWith("/api/v1/reservations/{reservation_id}/cancel", { params: { path: { reservation_id: 1 } } });
    expect(await screen.findByText("已取消預約")).toBeTruthy();
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
  });

  it("後端說不能取消（cancellable=false）：按鈕 aria-disabled、同列說明原因、點了不開對話也不試算", async () => {
    mock({ list: () => res(200, [row(1, "confirmed", 14, { cancellable: false })]) });
    setup();
    const btn = await cancelBtn();
    expect(btn.getAttribute("aria-disabled")).toBe("true");
    expect(btn.hasAttribute("disabled")).toBe(false);
    expect(document.getElementById(btn.getAttribute("aria-describedby")!)?.textContent).toBe("已開始，無法取消");
    fireEvent.click(btn);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(previewCalls()).toBe(0);
  });

  it("只有待繳費與已確認的列有取消鈕", async () => {
    mock({ list: () => res(200, [
      row(1, "confirmed", 14), row(2, "pending_payment", 15, { payment_deadline: "2026-11-07T13:00:00+08:00", server_now: "2026-11-06T10:00:00+08:00" }),
      row(3, "in_use", 9), row(4, "completed", 8), row(5, "cancelled", 16, { cancel_reason: "member_cancelled" }), row(6, "no_show", 7),
    ]) });
    setup();
    await screen.findAllByRole("listitem");
    expect(screen.getAllByRole("button", { name: /^取消預約：/ })).toHaveLength(2);
  });

  it("超過可退期限：取消後不退款＋原因行；待繳費：尚未付款，無需退款", async () => {
    mock({ list: () => res(200, [row(1, "confirmed", 14)]), preview: () => res(200, preview({ refundable_amount: 0, basis: "after_deadline" })) });
    setup();
    fireEvent.click(await cancelBtn());
    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("取消後不退款")).toBeTruthy();
    expect(within(dialog).getByText(/超過可退期限/)).toBeTruthy();
    cleanup();
    mock({ list: () => res(200, [row(1, "pending_payment", 14, { payment_deadline: "2026-11-07T13:00:00+08:00", server_now: "2026-11-06T10:00:00+08:00" })]), preview: () => res(200, preview({ paid_amount: 0, refundable_amount: 0, basis: "unpaid", refund_deadline: null })) });
    setup();
    fireEvent.click(await cancelBtn());
    expect(await screen.findByText("尚未付款，無需退款")).toBeTruthy();
  });

  it("後端拒絕（已無法取消）：對話保持開啟、就地顯示錯誤並重新查詢清單；沒有 Toast", async () => {
    mock({ list: () => res(200, [row(1, "confirmed", 14)]), cancel: () => err(422, "RESERVATION_NOT_CANCELLABLE") });
    setup();
    fireEvent.click(await cancelBtn());
    const dialog = await screen.findByRole("alertdialog");
    await within(dialog).findByText("取消後可退回 NT$ 200");
    const before = listCalls();
    fireEvent.click(within(dialog).getByRole("button", { name: "確認取消預約" }));
    const alert = await within(dialog).findByRole("alert");
    expect(alert.textContent).toBe("這筆預約目前無法取消");
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    expect(screen.queryByText("已取消預約")).toBeNull();
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
    expect((within(dialog).getByRole("button", { name: "確認取消預約" }) as HTMLButtonElement).disabled).toBe(false); // 可重試或返回
  });

  it("已開始（CANCEL_AFTER_START）：試算即顯示錯誤並停用確認鈕", async () => {
    mock({ list: () => res(200, [row(1, "confirmed", 14)]), preview: () => err(422, "CANCEL_AFTER_START") });
    setup();
    fireEvent.click(await cancelBtn());
    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("已開始，無法取消")).toBeTruthy();
    expect((within(dialog).getByRole("button", { name: "確認取消預約" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("取消成功：預約清單（含首頁待繳費區）、付款紀錄、空檔查詢的快取都失效", async () => {
    mock({ list: () => res(200, [row(1, "confirmed", 14)]) });
    const qc = setup();
    const spy = vi.spyOn(qc, "invalidateQueries");
    fireEvent.click(await cancelBtn());
    const dialog = await screen.findByRole("alertdialog");
    await within(dialog).findByText("取消後可退回 NT$ 200");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認取消預約" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const keys = spy.mock.calls.map((c) => JSON.stringify((c[0] as { queryKey: unknown[] }).queryKey));
    expect(keys).toContain(JSON.stringify(["reservations", "me"]));
    expect(keys).toContain(JSON.stringify(["payments"]));
    expect(keys).toContain(JSON.stringify(["booking", "slots"]));
  });

  it("已過繳費期限的待繳費（cancellable=false）：aria-disabled，說明「已超過繳費期限，系統將自動取消」", async () => {
    mock({ list: () => res(200, [row(1, "pending_payment", 14, { cancellable: false, payment_deadline: "2026-11-06T10:00:00+08:00", server_now: "2026-11-06T10:00:00+08:00" })]) });
    setup();
    const btn = await cancelBtn();
    expect(btn.getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById(btn.getAttribute("aria-describedby")!)?.textContent).toBe("已超過繳費期限，系統將自動取消");
    fireEvent.click(btn);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(previewCalls()).toBe(0);
  });

  it("金額欄：待繳費標「應付金額」，已確認標「實付金額」", async () => {
    mock({ list: () => res(200, [row(1, "pending_payment", 14, { payment_deadline: "2026-11-07T13:00:00+08:00", server_now: "2026-11-06T10:00:00+08:00" })]), preview: () => res(200, preview({ paid_amount: 0, refundable_amount: 0, basis: "unpaid", refund_deadline: null })) });
    setup();
    fireEvent.click(await cancelBtn());
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText("應付金額")).toBeTruthy();
    expect(within(dialog).queryByText("實付金額")).toBeNull();
    cleanup();
    mock({ list: () => res(200, [row(1, "confirmed", 14)]) });
    setup();
    fireEvent.click(await cancelBtn());
    expect(within(await screen.findByRole("alertdialog")).getByText("實付金額")).toBeTruthy();
  });

  it("返回：關閉對話、不送出取消", async () => {
    mock({ list: () => res(200, [row(1, "confirmed", 14)]) });
    setup();
    fireEvent.click(await cancelBtn());
    const dialog = await screen.findByRole("alertdialog");
    await act(async () => { fireEvent.click(within(dialog).getByRole("button", { name: "返回" })); });
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(vi.mocked(api.POST)).not.toHaveBeenCalled();
  });
});
