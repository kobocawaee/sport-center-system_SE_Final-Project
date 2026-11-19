// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import PendingPaymentPanel from "../booking/PendingPaymentPanel";
import MyEnrollmentsTab from "./MyEnrollmentsTab";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const NOW = "2026-11-05T10:00:00+08:00";
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const ME = { kind: "member", id: 1, role: null, permissions: ["reserve", "enroll"] };
const sess = (hour: number, extra: object = {}) => ({
  id: 7, course_name: "瑜珈入門", classroom_name: "韻律教室", coach_name: "教練一", session_date: "2026-11-08",
  start_at: `2026-11-08T${String(hour).padStart(2, "0")}:00:00+08:00`, end_at: `2026-11-08T${String(hour + 1).padStart(2, "0")}:00:00+08:00`,
  status: "open", ...extra,
});
const row = (id: number, status: string, extra: object = {}, hour = 10) => ({
  id, status, amount_payable: 400, session: sess(hour), waitlist_position: null, payment_deadline: null, server_now: null,
  refundable_amount: null, cancellable: true, ...extra,
});
const pending = (id: number, deadline: string, hour = 10) => row(id, "pending_payment", { payment_deadline: deadline, server_now: NOW }, hour);
const enrollCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/enrollments/me").length;

function mock(list: unknown[], reservations: unknown[] = []) {
  vi.mocked(api.GET).mockImplementation((async (path: string) =>
    path === "/api/v1/auth/me" ? res(200, ME) : path === "/api/v1/enrollments/me" ? res(200, list) : res(200, reservations)) as never);
}
function setup(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(<QueryClientProvider client={qc}><MemoryRouter><AuthProvider>{ui}</AuthProvider></MemoryRouter></QueryClientProvider>);
}

afterEach(() => { cleanup(); vi.resetAllMocks(); vi.useRealTimers(); });

describe("MyEnrollmentsTab（Story 8.9）", () => {
  it("各狀態徽章：候補順位 N、已報名、出席、缺席、已取消、場次已停課", async () => {
    mock([
      row(1, "waitlisted", { waitlist_position: 2, amount_payable: null }),
      row(2, "enrolled", { refundable_amount: 400 }),
      row(3, "attended", { cancellable: false }),
      row(4, "absent", { cancellable: false }),
      row(5, "cancelled", { cancellable: false, session: sess(10, { status: "cancelled" }) }),
    ]);
    setup(<MyEnrollmentsTab />);
    const list = await screen.findByRole("list", { name: "課程報名列表" });
    const t = within(list).getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(t[0]).toContain("候補順位 2");
    expect(t[1]).toContain("已報名");
    expect(t[2]).toContain("出席");
    expect(t[3]).toContain("缺席");
    expect(t[4]).toContain("已取消");
    expect(t[4]).toContain("場次已停課");
    expect(within(list).getAllByRole("button", { name: /^取消報名/ })).toHaveLength(2); // 只有已報名、候補
  });

  it("空狀態：目前沒有報名紀錄＋瀏覽課程", async () => {
    mock([]);
    setup(<MyEnrollmentsTab />);
    expect(await screen.findByText("目前沒有報名紀錄")).toBeTruthy();
    expect(screen.getByRole("link", { name: "瀏覽課程" }).getAttribute("href")).toBe("/m/courses");
  });

  it("待繳費列：期限句、剩餘時間以 server_now 計算、前往付款帶 enrollment_id", async () => {
    mock([pending(9, "2026-11-05T14:30:00+08:00")]);
    setup(<MyEnrollmentsTab />);
    const li = (await screen.findAllByRole("listitem"))[0];
    expect(li.textContent).toContain("請於 11/05 14:30 前完成繳費（剩約 4 小時）");
    const link = within(li).getByRole("link", { name: /^前往付款：瑜珈入門/ });
    expect(link.getAttribute("href")).toBe("/pay?source_type=enrollment&enrollment_id=9&return_to=%2Fm%2Frecords%3Ftab%3Dcourses");
  });

  it("待繳費已逾期：顯示已逾期與主訊息、無前往付款；只重新取得一次", async () => {
    mock([pending(9, "2026-11-05T09:00:00+08:00")]);
    setup(<MyEnrollmentsTab />);
    expect(await screen.findByText("已超過繳費期限，無法付款")).toBeTruthy();
    expect(screen.queryByRole("link", { name: /前往付款/ })).toBeNull();
    expect(screen.getByText("系統將取消這筆報名")).toBeTruthy();
    await waitFor(() => expect(enrollCalls()).toBe(2));
    await new Promise((r) => setTimeout(r, 50));
    expect(enrollCalls()).toBe(2);
  });

  it("已開始（cancellable=false）：取消鈕 aria-disabled 並說明，點擊不開對話", async () => {
    mock([row(1, "enrolled", { cancellable: false, refundable_amount: 0 })]);
    setup(<MyEnrollmentsTab />);
    const btn = await screen.findByRole("button", { name: /^取消報名/ });
    expect(btn.getAttribute("aria-disabled")).toBe("true");
    expect(screen.getByText("已開始，無法取消")).toBeTruthy();
    fireEvent.click(btn);
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("取消已報名：對話首行顯示可退金額，確認後呼叫取消並以 Toast 顯示退款", async () => {
    mock([row(1, "enrolled", { refundable_amount: 400 })]);
    vi.mocked(api.POST).mockResolvedValue(res(200, { id: 1, status: "cancelled", refund_amount: 400 }) as never);
    setup(<MyEnrollmentsTab />);
    fireEvent.click(await screen.findByRole("button", { name: /^取消報名/ }));
    const dlg = await screen.findByRole("alertdialog");
    expect(dlg.textContent).toContain("取消後可退回 NT$ 400");
    fireEvent.click(within(dlg).getByRole("button", { name: "確認取消報名" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledWith("/api/v1/enrollments/{enrollment_id}/cancel", { params: { path: { enrollment_id: 1 } } }));
    expect(await screen.findByText("已取消報名，已退款 NT$ 400")).toBeTruthy();
  });

  it("取消不退款與取消候補的對話文案", async () => {
    mock([row(1, "enrolled", { refundable_amount: 0 }), row(2, "waitlisted", { waitlist_position: 1, amount_payable: null })]);
    setup(<MyEnrollmentsTab />);
    const [b1, b2] = await screen.findAllByRole("button", { name: /^取消報名/ });
    fireEvent.click(b1);
    expect((await screen.findByRole("alertdialog")).textContent).toContain("取消後不退款");
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    fireEvent.click(b2);
    expect((await screen.findByRole("alertdialog")).textContent).toContain("尚未付款，取消不會產生退款");
  });

  it("取消失敗：SESSION_STARTED 用取消專屬文案、ENROLLMENT_NOT_CANCELLABLE 用字典；對話保持開啟並重新取得清單", async () => {
    mock([row(1, "enrolled", { refundable_amount: 400 })]);
    setup(<MyEnrollmentsTab />);
    fireEvent.click(await screen.findByRole("button", { name: /^取消報名/ }));
    const dlg = await screen.findByRole("alertdialog");
    vi.mocked(api.POST).mockResolvedValueOnce(res(422, undefined, { error: { code: "SESSION_STARTED", message: "x", details: {} } }) as never);
    fireEvent.click(within(dlg).getByRole("button", { name: "確認取消報名" }));
    expect((await within(dlg).findByRole("alert")).textContent).toBe("場次已開始，無法取消報名");
    vi.mocked(api.POST).mockResolvedValueOnce(res(422, undefined, { error: { code: "ENROLLMENT_NOT_CANCELLABLE", message: "x", details: {} } }) as never);
    fireEvent.click(within(dlg).getByRole("button", { name: "確認取消報名" }));
    await waitFor(() => expect(within(dlg).getByRole("alert").textContent).toContain("這筆報名目前無法取消"));
    expect(enrollCalls()).toBeGreaterThan(1);
  });

  it("取消時 UNAUTHENTICATED：呼叫登出、不顯示錯誤", async () => {
    mock([row(1, "enrolled", { refundable_amount: 400 })]);
    setup(<MyEnrollmentsTab />);
    fireEvent.click(await screen.findByRole("button", { name: /^取消報名/ }));
    const dlg = await screen.findByRole("alertdialog");
    vi.mocked(api.POST).mockResolvedValueOnce(res(401, undefined, { error: { code: "UNAUTHENTICATED", message: "x", details: {} } }) as never);
    fireEvent.click(within(dlg).getByRole("button", { name: "確認取消報名" }));
    await waitFor(() => expect(vi.mocked(api.POST).mock.calls.some((c) => c[0] === "/api/v1/auth/logout")).toBe(true));
    expect(within(dlg).queryByRole("alert")).toBeNull();
  });
});

describe("PendingPaymentPanel 併入課程報名（Story 8.9）", () => {
  const resv = (id: number, deadline: string) => ({
    id, status: "pending_payment", venue: { id: 1, name: "羽球場A" }, use_date: "2026-11-06",
    start_at: "2026-11-06T09:00:00+08:00", end_at: "2026-11-06T10:00:00+08:00", amount_payable: 200, cancel_reason: null,
    payment_deadline: deadline, server_now: NOW, checkin_window_minutes: null, cancellable: true,
  });

  it("預約（12:00）與課程（11:00）混合：課程在前，各附類型徽章與對應付款連結", async () => {
    mock([pending(5, "2026-11-05T11:00:00+08:00")], [resv(1, "2026-11-05T12:00:00+08:00")]);
    setup(<PendingPaymentPanel />);
    const region = await screen.findByRole("region", { name: /待繳費/ });
    await waitFor(() => expect(within(region).getAllByRole("listitem")).toHaveLength(2));
    const items = within(region).getAllByRole("listitem");
    expect(items[0].textContent).toContain("課程報名");
    expect(items[0].textContent).toContain("瑜珈入門");
    expect(items[1].textContent).toContain("場地預約");
    expect(within(items[0]).getByRole("link", { name: /前往付款/ }).getAttribute("href")).toContain("enrollment_id=5");
  });

  it("合併超過 3 筆只顯示 3 列＋查看全部（N）", async () => {
    mock(
      [pending(5, "2026-11-05T11:00:00+08:00"), pending(6, "2026-11-05T13:00:00+08:00")],
      [resv(1, "2026-11-05T12:00:00+08:00"), resv(2, "2026-11-05T15:00:00+08:00")],
    );
    setup(<PendingPaymentPanel />);
    const region = await screen.findByRole("region", { name: /待繳費/ });
    await waitFor(() => expect(within(region).getByText("共 4 項")).toBeTruthy());
    expect(within(region).getAllByRole("listitem")).toHaveLength(3);
    expect(within(region).getByRole("link", { name: "查看全部（4）" }).getAttribute("href")).toBe("/m/records?tab=reservations");
    expect(within(region).getAllByRole("listitem")[0].textContent).toContain("課程報名");
  });

  it("全部是課程待繳費且超過 3 筆：查看全部連到課程報名分頁", async () => {
    mock([5, 6, 7, 8].map((id, i) => pending(id, `2026-11-05T${11 + i}:00:00+08:00`)));
    setup(<PendingPaymentPanel />);
    const region = await screen.findByRole("region", { name: /待繳費/ });
    expect(within(region).getByRole("link", { name: "查看全部（4）" }).getAttribute("href")).toBe("/m/records?tab=courses");
  });
});
