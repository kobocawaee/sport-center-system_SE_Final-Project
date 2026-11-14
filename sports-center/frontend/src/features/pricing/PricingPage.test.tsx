// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import PricingPage from "./PricingPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn() } }));

const ops: Me = { kind: "staff", id: 3, role: "ops_manager", permissions: ["manage_price"] };
const venue = (id: number, name: string) => ({
  id, name, venue_type: "羽球場", usage_mode: "reservation", capacity: 4, open_time: "08:00", close_time: "22:00", status: "open",
  created_at: "2026-11-13T10:00:00+08:00",
});
const rule = (id: number, venue_id: number, time_type: string, price: number, effective_date: string, state: string) => ({
  id, venue_id, time_type, price, effective_date, state, created_at: "2026-11-14T10:00:00+08:00",
});
const disc = (id: number, category: string, rate: string, effective_date: string, state: string) => ({ id, category, rate, effective_date, state });

const venues = [venue(1, "羽球場A"), venue(2, "桌球室")];
const rules = [
  rule(1, 1, "weekday", 200, "2026-01-01", "current"),
  rule(2, 1, "weekday", 250, "2026-12-01", "scheduled"),
  rule(3, 1, "holiday", 400, "2026-01-01", "current"),
];
const discounts = [
  disc(1, "general", "1.00", "2000-01-01", "current"),
  disc(2, "senior", "0.50", "2000-01-01", "current"),
  disc(3, "disabled", "0.50", "2000-01-01", "current"),
  disc(4, "local_resident", "0.80", "2000-01-01", "current"),
];
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string) => res(status, undefined, { error: { code, message: "x", details: {} } });

function setup(overrides: Partial<Record<string, unknown>> = {}) {
  const data: Record<string, unknown> = {
    "/api/v1/auth/me": ops, "/api/v1/venues": venues, "/api/v1/price-rules": rules, "/api/v1/category-discounts": discounts, ...overrides,
  };
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    const d = data[path];
    return d && typeof d === "object" && "response" in (d as object) ? d : res(200, d);
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <PricingPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function pick(label: string, option: string) {
  fireEvent.click(screen.getByRole("combobox", { name: label }));
  fireEvent.click(await screen.findByRole("option", { name: option }));
}

describe("PricingPage", () => {
  beforeEach(() => {
    vi.mocked(api.POST).mockReset();
    vi.mocked(api.PUT).mockReset();
  });
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("顯示價格規則表（目前價格、待生效、尚未設定）與折扣表", async () => {
    setup();
    const table = await screen.findByRole("table", { name: "價格規則（場地 × 時段類型）" });
    expect(within(table).getByText("羽球場A")).toBeTruthy();
    expect(within(table).getByText(/NT\$ 200/)).toBeTruthy();
    expect(within(table).getByText("12/1 起改為 NT$ 250")).toBeTruthy();
    expect(within(table).getAllByText("尚未設定")).toHaveLength(2); // 桌球室的平日、假日
    const disc = await screen.findByRole("table", { name: "身分別折扣" });
    expect(within(disc).getAllByText("0.50（5 折）")).toHaveLength(2); // 長者、身心障礙
    expect(within(disc).getByText("0.80（8 折）")).toBeTruthy();
    expect(document.title).toBe("價格設定｜運動中心");
    expect(vi.mocked(api.GET).mock.calls.find((c) => c[0] === "/api/v1/venues")?.[1]).toEqual({ params: { query: { usage_mode: "reservation" } } });
  });

  it("新增規則：欄位驗證不送出、成功送出並顯示訊息", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "新增價格規則" }));
    const form = await screen.findByRole("form", { name: "新增價格規則" });
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    expect(await within(form).findByText("請先選擇場地")).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();

    vi.mocked(api.POST).mockResolvedValue(res(201, rule(9, 2, "weekday", 180, "2026-12-01", "scheduled")) as never);
    await pick("場地", "桌球室");
    await pick("時段類型", "平日");
    fireEvent.change(within(form).getByLabelText("每小時價格（元）"), { target: { value: "180" } });
    fireEvent.change(within(form).getByLabelText("生效日"), { target: { value: "2026-12-01" } });
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/v1/price-rules", {
        body: { venue_id: 2, time_type: "weekday", price: 180, effective_date: "2026-12-01" },
      }),
    );
    expect((await screen.findByRole("status")).textContent).toContain("已新增價格規則：桌球室");
    expect(screen.queryByRole("form", { name: "新增價格規則" })).toBeNull();
  });

  it("新增規則重複：顯示 PRICE_RULE_EXISTS 訊息並保留表單", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(fail(409, "PRICE_RULE_EXISTS") as never);
    fireEvent.click(await screen.findByRole("button", { name: "新增價格規則" }));
    const form = await screen.findByRole("form", { name: "新增價格規則" });
    await pick("場地", "羽球場A");
    await pick("時段類型", "假日");
    fireEvent.change(within(form).getByLabelText("每小時價格（元）"), { target: { value: "400" } });
    fireEvent.change(within(form).getByLabelText("生效日"), { target: { value: "2026-01-01" } });
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    const alert = await within(form).findByRole("alert");
    expect(alert.textContent).toContain("同場地、同時段類型、同生效日已有價格規則");
    expect((within(form).getByLabelText("每小時價格（元）") as HTMLInputElement).value).toBe("400");
  });

  it("設定折扣：比例不合法不送出；生效日過去顯示 PAST_EFFECTIVE_DATE", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "設定折扣" }));
    const form = await screen.findByRole("form", { name: "設定身分別折扣" });
    await pick("身分別", "長者");
    fireEvent.change(within(form).getByLabelText("折扣比例（0～1）"), { target: { value: "1.5" } });
    fireEvent.change(within(form).getByLabelText("生效日"), { target: { value: "2026-11-01" } });
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    expect(await within(form).findByText(/折扣比例須大於 0/)).toBeTruthy();
    expect(api.PUT).not.toHaveBeenCalled();

    vi.mocked(api.PUT).mockResolvedValue(fail(422, "PAST_EFFECTIVE_DATE") as never);
    fireEvent.change(within(form).getByLabelText("折扣比例（0～1）"), { target: { value: "0.6" } });
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    await waitFor(() =>
      expect(api.PUT).toHaveBeenCalledWith("/api/v1/category-discounts", {
        body: { category: "senior", rate: "0.6", effective_date: "2026-11-01" },
      }),
    );
    expect((await within(form).findByRole("alert")).textContent).toContain("生效日不可早於今天");
  });

  it("設定折扣成功顯示訊息", async () => {
    setup();
    vi.mocked(api.PUT).mockResolvedValue(res(200, disc(7, "senior", "0.60", "2026-11-14", "current")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "設定折扣" }));
    const form = await screen.findByRole("form", { name: "設定身分別折扣" });
    await pick("身分別", "長者");
    fireEvent.change(within(form).getByLabelText("折扣比例（0～1）"), { target: { value: "0.6" } });
    fireEvent.change(within(form).getByLabelText("生效日"), { target: { value: "2026-11-14" } });
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    expect((await screen.findByRole("status")).textContent).toContain("已設定折扣：長者 0.60（6 折）");
  });

  it("沒有預約制場地時顯示提示", async () => {
    setup({ "/api/v1/venues": [], "/api/v1/price-rules": [] });
    expect(await screen.findByText(/尚無預約制場地/)).toBeTruthy();
  });

  it("載入失敗顯示中文錯誤", async () => {
    setup({ "/api/v1/price-rules": fail(500, "INTERNAL_ERROR") });
    expect((await screen.findByRole("alert")).textContent).toContain("系統發生錯誤");
  });
});
