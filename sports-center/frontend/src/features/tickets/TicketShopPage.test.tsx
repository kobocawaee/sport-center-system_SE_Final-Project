// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import TicketShopPage, { TICKET_RETURN_TO } from "./TicketShopPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const type = (id: number, over: object = {}) => ({
  id, name: `票種${id}`, venue_id: 1, venue_name: "健身房", kind: "punch_card", uses: 10, valid_days: 90,
  price: 1000, status: "active", created_at: "2026-11-01T00:00:00+08:00", ...over,
});

function mock(types: unknown[], amounts: Record<number, number | { status: number; code: string }>) {
  vi.mocked(api.GET).mockImplementation((async (path: string, opts?: { params?: { query?: { target?: number } } }) => {
    if (path === "/api/v1/ticket-types") return res(200, types);
    const a = amounts[opts!.params!.query!.target!];
    return typeof a === "number" ? res(200, { source_type: "member_ticket", item_name: "x", amount: a }) : res(a.status, undefined, { error: { code: a.code, message: "m" } });
  }) as never);
}
function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><TicketShopPage /></MemoryRouter></QueryClientProvider>);
}

afterEach(() => { cleanup(); vi.resetAllMocks(); });

describe("TicketShopPage", () => {
  it("沒有上架票種：顯示空狀態", async () => {
    mock([], {});
    setup();
    expect(await screen.findByText("目前沒有上架的票券")).toBeTruthy();
    expect(vi.mocked(api.GET).mock.calls[0][1]).toEqual({ params: { query: { status: "active" } } });
  });

  it("折扣價低於原價：並列原價與折後價；無折扣只顯示一個價格", async () => {
    mock([type(1), type(2, { kind: "monthly", uses: null, valid_days: 30, price: 900 })], { 1: 500, 2: 900 });
    setup();
    expect(await screen.findByLabelText("您的價格 NT$ 500")).toBeTruthy();
    expect(screen.getByLabelText("原價 NT$ 1,000")).toBeTruthy();
    expect(screen.getByLabelText("您的價格 NT$ 900")).toBeTruthy();
    expect(screen.queryByLabelText("原價 NT$ 900")).toBeNull();
    expect(screen.getByText(/計次卡｜健身房｜10 次，自購買日起 90 天內有效/)).toBeTruthy();
    expect(screen.getByText(/月票｜健身房｜自購買日起 30 天內有效/)).toBeTruthy();
  });

  it("購買連結帶來源類型、票種與返回付款紀錄", async () => {
    mock([type(7)], { 7: 1000 });
    setup();
    const href = (await screen.findByRole("link", { name: "購買 票種7" })).getAttribute("href");
    expect(href).toBe(`/pay?source_type=member_ticket&target=7&return_to=${encodeURIComponent(TICKET_RETURN_TO)}`);
    expect(TICKET_RETURN_TO).toBe("/m/records?tab=payments");
  });

  it("單一票種取價失敗：該列顯示錯誤，其他列照常", async () => {
    mock([type(1), type(2)], { 1: 1000, 2: { status: 422, code: "TICKET_TYPE_UNAVAILABLE" } });
    setup();
    expect((await screen.findByRole("alert")).textContent).toBe("此票券已下架，無法購買");
    expect(screen.getByLabelText("您的價格 NT$ 1,000")).toBeTruthy();
  });

  it("清單載入失敗：顯示錯誤訊息", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(500, undefined, { error: { code: "INTERNAL_ERROR", message: "x" } }) as never);
    setup();
    expect((await screen.findByRole("alert")).textContent).toBe("系統發生錯誤，請稍後再試");
  });
});
