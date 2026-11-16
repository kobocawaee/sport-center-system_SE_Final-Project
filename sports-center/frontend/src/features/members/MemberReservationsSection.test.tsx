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
const item = (id: number, status: string, hour: number, cancellable: boolean) => ({
  id, status, venue: { id: 1, name: "羽球場A" }, use_date: "2026-11-07", amount_payable: 200, cancellable,
  start_at: `2026-11-07T${String(hour).padStart(2, "0")}:00:00+08:00`, end_at: `2026-11-07T${String(hour + 1).padStart(2, "0")}:00:00+08:00`,
});

function mock(perms: string[], list: () => unknown) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, { kind: "staff", id: 2, role: "front_desk", permissions: perms });
    if (path === "/api/v1/counter/members/{member_no}/reservations") return list();
    if (path === "/api/v1/payments/refund-preview") return res(200, { source_type: "reservation", item_name: "x", paid_amount: 200, refundable_amount: 200, basis: "full", refund_deadline: "2026-11-07T00:00:00+08:00" });
    return res(200, []); // 有效票券
  }) as never);
  vi.mocked(api.POST).mockImplementation((async () => res(200, { id: 1, status: "cancelled", cancel_reason: "staff_cancelled", refund_amount: 200 })) as never);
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
const listCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/counter/members/{member_no}/reservations").length;
const toggle = () => screen.findByRole("button", { name: "代取消預約：王小明" });

afterEach(() => { cleanup(); vi.resetAllMocks(); });

describe("會員卡片：代取消預約（Story 6.2）", () => {
  it("沒有 cancel_reservation_for_member 權限：不顯示展開鈕", async () => {
    mock(["maintain_member", "sell_ticket"], () => res(200, []));
    setup();
    await screen.findByText("沒有有效票券");
    expect(screen.queryByRole("button", { name: /代取消預約/ })).toBeNull();
  });

  it("展開才載入；載入中顯示骨架；aria-expanded／aria-controls 對應面板；再按收合", async () => {
    let resolve!: (v: unknown) => void;
    mock(["cancel_reservation_for_member"], () => new Promise((r) => { resolve = r; }));
    setup();
    const btn = await toggle();
    expect(btn.getAttribute("aria-expanded")).toBe("false");
    expect(listCalls()).toBe(0);
    fireEvent.click(btn);
    expect(btn.getAttribute("aria-expanded")).toBe("true");
    expect(document.getElementById(btn.getAttribute("aria-controls")!)).toBeTruthy();
    expect(await screen.findByRole("status", { name: "載入預約清單" })).toBeTruthy();
    resolve(res(200, [item(1, "confirmed", 14, true)]));
    expect(await screen.findByRole("button", { name: "取消預約：羽球場A 11/07 14:00–15:00" })).toBeTruthy();
    fireEvent.click(btn);
    expect(btn.getAttribute("aria-expanded")).toBe("false");
  });

  it("空清單：這位會員目前沒有可取消的預約，展開鈕仍可用", async () => {
    mock(["cancel_reservation_for_member"], () => res(200, []));
    setup();
    const btn = await toggle();
    fireEvent.click(btn);
    expect(await screen.findByText("這位會員目前沒有可取消的預約")).toBeTruthy();
    expect(btn.getAttribute("aria-disabled")).toBeNull();
  });

  it("載入失敗：預約清單載入失敗＋重試", async () => {
    let fail = true;
    mock(["cancel_reservation_for_member"], () => (fail ? res(500, undefined, { error: { code: "INTERNAL_ERROR", message: "x", details: {} } }) : res(200, [])));
    setup();
    fireEvent.click(await toggle());
    expect((await screen.findByRole("alert")).textContent).toBe("預約清單載入失敗");
    fail = false;
    fireEvent.click(screen.getByRole("button", { name: "重試" }));
    expect(await screen.findByText("這位會員目前沒有可取消的預約")).toBeTruthy();
  });

  it("cancellable=false 的列：aria-disabled 並說明原因（使用中／已開始）；點了不開對話", async () => {
    mock(["cancel_reservation_for_member"], () => res(200, [item(1, "in_use", 9, false), item(2, "confirmed", 10, false), item(3, "confirmed", 16, true)]));
    setup();
    fireEvent.click(await toggle());
    const inUse = await screen.findByRole("button", { name: "取消預約：羽球場A 11/07 09:00–10:00" });
    expect(inUse.getAttribute("aria-disabled")).toBe("true");
    expect(document.getElementById(inUse.getAttribute("aria-describedby")!)?.textContent).toBe("使用中的預約無法取消");
    const started = screen.getByRole("button", { name: "取消預約：羽球場A 11/07 10:00–11:00" });
    expect(document.getElementById(started.getAttribute("aria-describedby")!)?.textContent).toBe("已開始，無法取消");
    fireEvent.click(inUse);
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(screen.getByRole("button", { name: "取消預約：羽球場A 11/07 16:00–17:00" }).getAttribute("aria-disabled")).toBe("false");
  });

  it("代取消成功：關閉對話、Toast、清單重新查詢、焦點移到卡片標題", async () => {
    mock(["cancel_reservation_for_member"], () => res(200, [item(3, "confirmed", 16, true)]));
    setup();
    fireEvent.click(await toggle());
    fireEvent.click(await screen.findByRole("button", { name: "取消預約：羽球場A 11/07 16:00–17:00" }));
    const dialog = await screen.findByRole("alertdialog");
    await within(dialog).findByText("取消後可退回 NT$ 200");
    const before = listCalls();
    fireEvent.click(within(dialog).getByRole("button", { name: "確認取消預約" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(await screen.findByText("已取消預約")).toBeTruthy();
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
    await waitFor(() => expect(document.activeElement?.id).toBe("member-card-7"));
  });

  it("代取消成功：該會員預約清單、會員端預約清單、付款紀錄、空檔查詢的快取都失效", async () => {
    mock(["cancel_reservation_for_member"], () => res(200, [item(3, "confirmed", 16, true)]));
    const qc = setup();
    const spy = vi.spyOn(qc, "invalidateQueries");
    fireEvent.click(await toggle());
    fireEvent.click(await screen.findByRole("button", { name: "取消預約：羽球場A 11/07 16:00–17:00" }));
    const dialog = await screen.findByRole("alertdialog");
    await within(dialog).findByText("取消後可退回 NT$ 200");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認取消預約" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    const keys = spy.mock.calls.map((c) => JSON.stringify((c[0] as { queryKey: unknown[] }).queryKey));
    expect(keys).toContain(JSON.stringify(["member-reservations", "M000001"]));
    expect(keys).toContain(JSON.stringify(["reservations", "me"]));
    expect(keys).toContain(JSON.stringify(["payments"]));
    expect(keys).toContain(JSON.stringify(["booking", "slots"]));
  });
});
