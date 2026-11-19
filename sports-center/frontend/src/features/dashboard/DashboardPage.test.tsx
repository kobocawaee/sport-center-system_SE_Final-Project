// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import DashboardPage from "./DashboardPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const manager: Me = { kind: "staff", id: 4, role: "ops_manager", permissions: ["view_dashboard"] };
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status, ok: status < 400 } });
const period = { date_from: "2026-11-01", date_to: "2026-11-30", days: 30 };

const utilization = {
  period,
  reservation_venues: [
    { venue_id: 1, name: "羽球場A", open_hours_per_day: 14, open_hours: 420, reserved_hours: 28, reservation_count: 4, rate: 28 / 420 },
  ],
  entry_venues: [{ venue_id: 2, name: "健身房", capacity: 60, visits: 4, peak_occupancy: 3, peak_rate: 0.05 }],
};
const fillRate = {
  period,
  courses: [{ course_id: 1, name: "瑜伽", session_count: 2, seat_total: 20, filled: 14, rate: 0.7 }],
  session_count: 2, seat_total: 20, filled: 14, rate: 0.7,
};
const emptyFill = { period, courses: [], session_count: 0, seat_total: 0, filled: 0, rate: null };
const revenue = {
  period,
  rows: [
    { source_type: "reservation", payments: 1000, refunds: 200, net: 800 },
    { source_type: "member_ticket", payments: 2000, refunds: 0, net: 2000 },
    { source_type: "enrollment", payments: 800, refunds: 400, net: 400 },
  ],
  total: 3200,
};

type Query = { from?: string; to?: string };
type Impl = Partial<Record<"utilization" | "fill-rate" | "revenue", (q: Query) => unknown>>;
const calls = (name: string) =>
  (vi.mocked(api.GET).mock.calls as unknown as [string, { params: { query: Query } }][])
    .filter((c) => c[0] === `/api/v1/dashboard/${name}`)
    .map((c) => c[1].params.query);

function setup(impl: Impl = {}) {
  const base: Required<Impl> = {
    utilization: () => res(200, utilization),
    "fill-rate": () => res(200, fillRate),
    revenue: () => res(200, revenue),
  };
  vi.mocked(api.GET).mockImplementation((async (path: string, opts?: { params: { query: Query } }) => {
    if (path === "/api/v1/auth/me") return res(200, manager);
    if (path === "/api/v1/venues/occupancy") return res(200, [{ venue_id: 2, name: "健身房", current: 42, capacity: 60 }]);
    const name = path.replace("/api/v1/dashboard/", "") as keyof Impl;
    return ({ ...base, ...impl }[name] as (q: Query) => unknown)(opts!.params.query);
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <DashboardPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("營運儀表板頁", () => {
  it("四個區塊：在場人數（重用元件）、使用率、滿班率、營收", async () => {
    setup();
    expect(await screen.findByText("42／60")).toBeTruthy(); // 重用 OccupancySection
    const util = await screen.findByRole("region", { name: "場地使用率" });
    expect(within(util).getByText("羽球場A")).toBeTruthy();
    expect(within(util).getByText("28 小時")).toBeTruthy();
    expect(within(util).getByText("6.7%")).toBeTruthy();
    expect(within(util).getByText("3／60")).toBeTruthy(); // 尖峰在場／容量
    expect(within(await screen.findByRole("region", { name: "課程滿班率" })).getByTestId("fill-total").textContent).toBe("70.0%");
    const rev = await screen.findByRole("region", { name: "營收" });
    expect(within(rev).getByTestId("revenue-total").textContent).toBe("NT$ 3,200");
    expect(within(rev).getByText("場地預約")).toBeTruthy();
  });

  it("未選期間時不帶 from／to（後端預設本月），畫面標示本月", async () => {
    setup();
    await screen.findByTestId("revenue-total");
    expect(calls("revenue")[0]).toEqual({});
    expect(await screen.findByText("統計期間：2026-11-01 ～ 2026-11-30")).toBeTruthy(); // 後端回傳的本月
  });

  it("只給一端：統計期間文字顯示後端回傳的日期，不自己推算「本月月初／月底」", async () => {
    const dec = { date_from: "2026-12-10", date_to: "2026-12-31", days: 22 };
    setup({ revenue: (q) => res(200, q.from ? { ...revenue, period: dec } : revenue) });
    await screen.findByTestId("revenue-total");
    fireEvent.change(screen.getByLabelText("起日"), { target: { value: "2026-12-10" } });
    fireEvent.click(screen.getByRole("button", { name: "套用" }));
    expect(await screen.findByText("統計期間：2026-12-10 ～ 2026-12-31")).toBeTruthy();
    expect(screen.queryByText(/本月月/)).toBeNull();
  });

  it("套用期間後三個統計端點都帶 from／to；「本月」鈕清掉期間", async () => {
    setup();
    await screen.findByTestId("revenue-total");
    fireEvent.change(screen.getByLabelText("起日"), { target: { value: "2026-11-02" } });
    fireEvent.change(screen.getByLabelText("迄日"), { target: { value: "2026-11-08" } });
    fireEvent.click(screen.getByRole("button", { name: "套用" }));
    await waitFor(() => expect(calls("revenue")).toContainEqual({ from: "2026-11-02", to: "2026-11-08" }));
    expect(calls("utilization")).toContainEqual({ from: "2026-11-02", to: "2026-11-08" });
    expect(calls("fill-rate")).toContainEqual({ from: "2026-11-02", to: "2026-11-08" });
    fireEvent.click(screen.getByRole("button", { name: "本月" }));
    expect(await screen.findByText("統計期間：2026-11-01 ～ 2026-11-30")).toBeTruthy();
  });

  it("起日晚於迄日：就地提示、不送出查詢", async () => {
    setup();
    await screen.findByTestId("revenue-total");
    const before = calls("revenue").length;
    fireEvent.change(screen.getByLabelText("起日"), { target: { value: "2026-11-09" } });
    fireEvent.change(screen.getByLabelText("迄日"), { target: { value: "2026-11-01" } });
    fireEvent.click(screen.getByRole("button", { name: "套用" }));
    expect((await screen.findByRole("alert")).textContent).toBe("起日不可晚於迄日");
    expect(calls("revenue")).toHaveLength(before);
  });

  it("滿班率分母為 0（rate 為 null）：顯示「—」與「此期間沒有資料」，不顯示 0%", async () => {
    setup({ "fill-rate": () => res(200, emptyFill) });
    const region = await screen.findByRole("region", { name: "課程滿班率" });
    await waitFor(() => expect(within(region).getByTestId("fill-total").textContent).toBe("—"));
    expect(within(region).getByText("此期間沒有資料")).toBeTruthy();
    expect(region.textContent).not.toContain("0%");
    expect(within(region).queryByRole("table")).toBeNull();
  });

  it("有場次但無人報名：rate 為 0 顯示 0.0%（與無資料區分）", async () => {
    const zero = { ...emptyFill, session_count: 1, seat_total: 10, rate: 0, courses: [{ course_id: 1, name: "瑜伽", session_count: 1, seat_total: 10, filled: 0, rate: 0 }] };
    setup({ "fill-rate": () => res(200, zero) });
    const region = await screen.findByRole("region", { name: "課程滿班率" });
    await waitFor(() => expect(within(region).getByTestId("fill-total").textContent).toBe("0.0%"));
    expect(within(region).queryByText("此期間沒有資料")).toBeNull();
  });

  it("營收期間無資料：數字為 0 並附「此期間沒有資料」", async () => {
    const zero = { period, rows: ["reservation", "member_ticket", "enrollment"].map((s) => ({ source_type: s, payments: 0, refunds: 0, net: 0 })), total: 0 };
    setup({ revenue: () => res(200, zero) });
    const region = await screen.findByRole("region", { name: "營收" });
    await waitFor(() => expect(within(region).getByTestId("revenue-total").textContent).toBe("NT$ 0"));
    expect(within(region).getByText("此期間沒有資料")).toBeTruthy();
  });

  it("營收淨額為負（期間內退款多於付款）：照實顯示負數，不特別標示", async () => {
    const neg = {
      period,
      rows: [
        { source_type: "reservation", payments: 0, refunds: 200, net: -200 },
        { source_type: "member_ticket", payments: 0, refunds: 0, net: 0 },
        { source_type: "enrollment", payments: 0, refunds: 0, net: 0 },
      ],
      total: -200,
    };
    setup({ revenue: () => res(200, neg) });
    const region = await screen.findByRole("region", { name: "營收" });
    await waitFor(() => expect(within(region).getByTestId("revenue-total").textContent).toBe("NT$ -200"));
    expect(within(region).getAllByText("NT$ -200")).toHaveLength(2); // 總額與場地預約列的營收
    expect(within(region).queryByText("此期間沒有資料")).toBeNull();
  });

  it("使用率期間無資料（預約時數與入場人次皆 0）：附「此期間沒有資料」；有任一列非 0 時不顯示", async () => {
    const zero = {
      period,
      reservation_venues: [{ venue_id: 1, name: "羽球場A", open_hours_per_day: 14, open_hours: 420, reserved_hours: 0, reservation_count: 0, rate: 0 }],
      entry_venues: [{ venue_id: 2, name: "健身房", capacity: 60, visits: 0, peak_occupancy: 0, peak_rate: 0 }],
    };
    setup({ utilization: () => res(200, zero) });
    const region = await screen.findByRole("region", { name: "場地使用率" });
    expect(await within(region).findByText("此期間沒有資料")).toBeTruthy();
    cleanup();
    vi.resetAllMocks();
    // 同一列表內有零有非零（預約制場地一個 0、一個有預約；入場制全 0）：不算無資料
    const mixed = { ...zero, reservation_venues: [...zero.reservation_venues, { ...zero.reservation_venues[0], venue_id: 3, name: "羽球場B", reserved_hours: 5, rate: 5 / 420 }] };
    setup({ utilization: () => res(200, mixed) });
    const region2 = await screen.findByRole("region", { name: "場地使用率" });
    await within(region2).findByText("羽球場B");
    expect(within(region2).queryByText("此期間沒有資料")).toBeNull();
    cleanup();
    vi.resetAllMocks();
    // 入場制同一列表內有零有非零（預約制全 0）：不算無資料
    setup({ utilization: () => res(200, { ...zero, entry_venues: [zero.entry_venues[0], { ...zero.entry_venues[0], venue_id: 4, name: "游泳池", visits: 3, peak_occupancy: 2 }] }) });
    const region3 = await screen.findByRole("region", { name: "場地使用率" });
    await within(region3).findByText("游泳池");
    expect(within(region3).queryByText("此期間沒有資料")).toBeNull();
  });

  it("單一區塊失敗：只有該區塊顯示「此區塊載入失敗」與「重試」，其他區塊照常；重試後恢復", async () => {
    let fail = true;
    setup({ revenue: () => (fail ? res(500, undefined, { error: { code: "INTERNAL_ERROR", message: "x", details: {} } }) : res(200, revenue)) });
    const rev = await screen.findByRole("region", { name: "營收" });
    expect((await within(rev).findByRole("alert")).textContent).toContain("此區塊載入失敗");
    expect(await screen.findByTestId("fill-total")).toBeTruthy(); // 其他區塊正常
    expect(within(await screen.findByRole("region", { name: "場地使用率" })).queryByRole("alert")).toBeNull();
    fail = false;
    fireEvent.click(within(rev).getByRole("button", { name: "重試" }));
    expect((await within(rev).findByTestId("revenue-total")).textContent).toBe("NT$ 3,200");
  });
});
