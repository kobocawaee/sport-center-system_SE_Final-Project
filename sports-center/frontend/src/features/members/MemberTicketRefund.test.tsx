// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import MemberCard from "./MemberCard";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const member = { id: 7, member_no: "M000001", name: "王小明", birth_date: "2000-01-02", phone: "0911111111", email: "a@x.com", category: "general" } as never;
const ticket = (id: number, name: string, over: object = {}) => ({
  id, ticket_name: name, kind: "punch_card", venue_id: 1, venue_name: "健身房", total_uses: 10, remaining_uses: 5,
  start_date: "2026-11-04", end_date: "2026-12-04", effective_status: "active", refundable: true, ...over,
});
const preview = { source_type: "member_ticket", item_name: "10 次計次卡", paid_amount: 1000, refundable_amount: 450, basis: "punch_card", refund_deadline: null, remaining_uses: 5, total_uses: 10, fee_rate: "0.10" };

const err = (status: number, code: string) => res(status, undefined, { error: { code, message: "x", details: {} } });

function mock(perms: string[], list: () => unknown, previewRes: () => unknown = () => res(200, preview)) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, { kind: "staff", id: 2, role: "front_desk", permissions: perms });
    if (path === "/api/v1/counter/members/{member_no}/tickets") return list();
    if (path === "/api/v1/payments/refund-preview") return previewRes();
    return res(200, []);
  }) as never);
  vi.mocked(api.POST).mockImplementation((async () => res(200, { source_type: "member_ticket", target: 1, refund_id: 9, refund_amount: 450 })) as never);
}
function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}><MemoryRouter><AuthProvider>
      <MemberCard member={member} onEdit={() => undefined} onReset={() => undefined} />
    </AuthProvider></MemoryRouter></QueryClientProvider>,
  );
  return qc;
}
const listCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/counter/members/{member_no}/tickets").length;

afterEach(() => { cleanup(); vi.resetAllMocks(); });

describe("會員卡片：代辦退費（Story 6.3）", () => {
  it("沒有 refund_ticket_for_member 權限：完全不顯示「代辦退費」", async () => {
    mock(["maintain_member", "sell_ticket", "cancel_reservation_for_member"], () => res(200, [ticket(1, "10 次計次卡")]));
    setup();
    await screen.findByText("10 次計次卡");
    expect(screen.queryByRole("button", { name: /代辦退費/ })).toBeNull();
  });

  it("有權限：每列尾一顆，aria-label 含票種與到期日以區分；refundable=false 用 aria-disabled 並說明", async () => {
    mock(["refund_ticket_for_member"], () => res(200, [
      ticket(1, "10 次計次卡"),
      ticket(2, "30 天月票", { kind: "monthly", total_uses: null, remaining_uses: null, end_date: "2026-12-20", refundable: false }),
    ]));
    setup();
    const ok = await screen.findByRole("button", { name: "代辦退費：10 次計次卡 到期 2026/12/04" });
    const no = screen.getByRole("button", { name: "代辦退費：30 天月票 到期 2026/12/20" });
    expect(ok.getAttribute("aria-disabled")).toBe("false");
    expect(no.getAttribute("aria-disabled")).toBe("true");
    expect(no.hasAttribute("disabled")).toBe(false);
    expect(document.getElementById(no.getAttribute("aria-describedby")!)?.textContent).toBe("這張票券目前無法退費");
    fireEvent.click(no);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/payments/refund-preview").length).toBe(0);
  });

  it("代辦退費成功：對話先試算再確認、Toast，並使卡片票券、本人票券、付款紀錄三個快取失效、卡片清單重新查詢", async () => {
    let refunded = false;
    mock(["refund_ticket_for_member"], () => res(200, refunded ? [] : [ticket(1, "10 次計次卡")]));
    vi.mocked(api.POST).mockImplementation((async () => { refunded = true; return res(200, { source_type: "member_ticket", target: 1, refund_id: 9, refund_amount: 450 }); }) as never);
    const qc = setup();
    const spy = vi.spyOn(qc, "invalidateQueries");
    const btn = await screen.findByRole("button", { name: "代辦退費：10 次計次卡 到期 2026/12/04" });
    const before = listCalls(); // 清單載入完成後才記次數，初次載入不會被算成「重新查詢」
    fireEvent.click(btn);
    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("退費後可退回 NT$ 450")).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "確認退費" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(vi.mocked(api.POST)).toHaveBeenCalledWith("/api/v1/payments/refund", { body: { source_type: "member_ticket", target: 1 } });
    expect(await screen.findByText("已完成退費")).toBeTruthy();
    const keys = spy.mock.calls.map((c) => JSON.stringify((c[0] as { queryKey: unknown[] }).queryKey));
    expect(keys).toContain(JSON.stringify(["member-tickets", "M000001"]));
    expect(keys).toContain(JSON.stringify(["tickets", "me"]));
    expect(keys).toContain(JSON.stringify(["payments"]));
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
    expect(await screen.findByText("沒有有效票券")).toBeTruthy();
  });

  it("代辦退費被拒（POST 回 TICKET_NOT_REFUNDABLE）：對話保持開啟、role=alert 顯示原因、不顯示 Toast，卡片清單重新查詢", async () => {
    mock(["refund_ticket_for_member"], () => res(200, [ticket(1, "10 次計次卡")]));
    vi.mocked(api.POST).mockImplementation((async () => err(422, "TICKET_NOT_REFUNDABLE")) as never);
    setup();
    const btn = await screen.findByRole("button", { name: "代辦退費：10 次計次卡 到期 2026/12/04" });
    const before = listCalls();
    fireEvent.click(btn);
    const dialog = await screen.findByRole("alertdialog");
    await within(dialog).findByText("退費後可退回 NT$ 450");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認退費" }));
    expect((await within(dialog).findByRole("alert")).textContent).toBe("這張票券目前無法退費");
    expect(screen.queryByRole("alertdialog")).toBeTruthy();
    expect(screen.queryByText("已完成退費")).toBeNull();
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
  });

  it("代辦試算就回 TICKET_USED_NOT_REFUNDABLE：對話顯示原因、不能確認，卡片清單重新查詢", async () => {
    mock(["refund_ticket_for_member"], () => res(200, [ticket(1, "10 次計次卡")]), () => err(422, "TICKET_USED_NOT_REFUNDABLE"));
    setup();
    const btn = await screen.findByRole("button", { name: "代辦退費：10 次計次卡 到期 2026/12/04" });
    const before = listCalls();
    fireEvent.click(btn);
    const dialog = await screen.findByRole("alertdialog");
    expect(await within(dialog).findByText("已使用的月票不可退費")).toBeTruthy();
    expect((within(dialog).getByRole("button", { name: "確認退費" }) as HTMLButtonElement).disabled).toBe(true);
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
  });
});
