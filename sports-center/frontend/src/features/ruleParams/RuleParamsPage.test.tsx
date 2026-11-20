// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import RuleParamsPage from "./RuleParamsPage";
import { effectText, parseInput, rangeText, savedText } from "./ruleParamsApi";

const NEW_ONLY_SAVED = "已儲存，只影響之後建立的交易";
const IMMEDIATE_SAVED = "已儲存，立即生效，已購買的票券退費也適用"; // punch_card_fee_rate

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PUT: vi.fn() } }));

const ops: Me = { kind: "staff", id: 3, role: "ops_manager", permissions: ["manage_rule_params"] };
const param = (
  key: string, value: number, max: number, integer: boolean, description = "說明文字",
  effect: "new_only" | "immediate" = integer ? "new_only" : "immediate",
) => ({
  key, value, value_type: integer ? "int" : "decimal", description, min: integer ? 1 : 0, max, integer, effect,
  updated_at: "2026-11-05T10:00:00+08:00",
});
const PARAMS = [
  param("reservation_daily_cap_hours", 2, 24, true, "每日預約上限（小時）"),
  param("punch_card_fee_rate", 0.1, 1, false, "計次卡退費手續費比例"),
];
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string) => res(status, undefined, { error: { code, message: "x", details: {} } });

function setup() {
  vi.mocked(api.GET).mockImplementation((async (path: string) => (path === "/api/v1/auth/me" ? res(200, ops) : res(200, PARAMS))) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <RuleParamsPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const form = (name: string) => screen.findByRole("form", { name });

describe("RuleParamsPage", () => {
  beforeEach(() => {
    vi.mocked(api.PUT).mockReset();
  });
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("顯示每個參數的名稱、說明、允許範圍與目前值", async () => {
    setup();
    const f = await form("修改每日預約上限");
    expect(within(f).getByText("每日預約上限（小時）")).toBeTruthy();
    expect(within(f).getByText(/允許範圍：1～24 的整數（單位：小時）/)).toBeTruthy();
    expect((within(f).getByLabelText("每日預約上限") as HTMLInputElement).value).toBe("2");
    const g = await form("修改計次卡退費手續費比例");
    expect(within(g).getByText(/允許範圍：0～1 之間（含）/)).toBeTruthy();
    expect((within(g).getByLabelText("計次卡退費手續費比例") as HTMLInputElement).value).toBe("0.1");
    expect(document.title).toBe("規則參數｜運動中心");
  });

  it("每個參數下方顯示生效方式；頁首總述不誤導", async () => {
    setup();
    const f = await form("修改每日預約上限");
    expect(within(f).getByText("生效方式：只影響之後建立的交易，既有預約與報名不受影響")).toBeTruthy();
    const g = await form("修改計次卡退費手續費比例");
    expect(within(g).getByText("生效方式：立即生效，已購買的票券退費也適用")).toBeTruthy();
    expect(screen.queryByText("修改後只影響之後建立的交易，既有預約與報名不受影響。")).toBeNull();
    expect(screen.getByText(/每個參數的生效方式不同/)).toBeTruthy();
  });

  it("立即生效的參數：儲存成功提示立即生效", async () => {
    setup();
    vi.mocked(api.PUT).mockResolvedValue(res(200, param("punch_card_fee_rate", 0.2, 1, false)) as never);
    const g = await form("修改計次卡退費手續費比例");
    fireEvent.change(within(g).getByLabelText("計次卡退費手續費比例"), { target: { value: "0.2" } });
    fireEvent.click(within(g).getByRole("button", { name: "儲存" }));
    expect(await screen.findByText(IMMEDIATE_SAVED)).toBeTruthy();
    expect(screen.queryByText(NEW_ONLY_SAVED)).toBeNull();
  });

  it("儲存成功後欄位以伺服器值重置（輸入 3.0 → 顯示伺服器回的 3）", async () => {
    setup();
    vi.mocked(api.PUT).mockResolvedValue(res(200, param("reservation_daily_cap_hours", 3, 24, true)) as never);
    const f = await form("修改每日預約上限");
    const input = within(f).getByLabelText("每日預約上限") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "3.0" } });
    fireEvent.click(within(f).getByRole("button", { name: "儲存" }));
    await screen.findByText(NEW_ONLY_SAVED);
    await waitFor(() => expect((within(f).getByLabelText("每日預約上限") as HTMLInputElement).value).toBe("3"));
  });

  it("儲存成功：送出數字並提示「已儲存，只影響之後建立的交易」", async () => {
    setup();
    vi.mocked(api.PUT).mockResolvedValue(res(200, param("reservation_daily_cap_hours", 3, 24, true)) as never);
    const f = await form("修改每日預約上限");
    fireEvent.change(within(f).getByLabelText("每日預約上限"), { target: { value: "3" } });
    fireEvent.click(within(f).getByRole("button", { name: "儲存" }));
    await waitFor(() =>
      expect(api.PUT).toHaveBeenCalledWith("/api/v1/rule-parameters/{key}", {
        params: { path: { key: "reservation_daily_cap_hours" } }, body: { value: 3 },
      }),
    );
    expect(await screen.findByText(NEW_ONLY_SAVED)).toBeTruthy();
  });

  it("超出範圍：欄位標紅並顯示「數值超出允許範圍」，輸入值保留", async () => {
    setup();
    vi.mocked(api.PUT).mockResolvedValue(fail(422, "RULE_PARAMETER_OUT_OF_RANGE") as never);
    const f = await form("修改每日預約上限");
    const input = within(f).getByLabelText("每日預約上限") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "0" } });
    fireEvent.click(within(f).getByRole("button", { name: "儲存" }));
    expect((await within(f).findByRole("alert")).textContent).toBe("數值超出允許範圍");
    expect(input.getAttribute("aria-invalid")).toBe("true");
    expect(input.value).toBe("0");
    expect(screen.queryByText(NEW_ONLY_SAVED)).toBeNull();
  });

  it("不是數字：不送出，欄位標紅", async () => {
    setup();
    const f = await form("修改每日預約上限");
    fireEvent.change(within(f).getByLabelText("每日預約上限"), { target: { value: "abc" } });
    fireEvent.click(within(f).getByRole("button", { name: "儲存" }));
    expect((await within(f).findByRole("alert")).textContent).toBe("請輸入數字");
    expect(api.PUT).not.toHaveBeenCalled();
  });

  it("連線失敗：就地顯示「連線失敗，請稍後再試」，欄位值保留，可關閉也可重試", async () => {
    setup();
    vi.mocked(api.PUT).mockRejectedValueOnce(new TypeError("Failed to fetch"));
    const f = await form("修改每日預約上限");
    const input = within(f).getByLabelText("每日預約上限") as HTMLInputElement;
    fireEvent.change(input, { target: { value: "3" } });
    fireEvent.click(within(f).getByRole("button", { name: "儲存" }));
    expect((await within(f).findByRole("alert")).textContent).toContain("連線失敗，請稍後再試");
    expect(input.value).toBe("3");
    expect(input.getAttribute("aria-invalid")).toBeNull();
    fireEvent.click(within(f).getByRole("button", { name: "關閉" }));
    expect(within(f).queryByRole("alert")).toBeNull();

    vi.mocked(api.PUT).mockResolvedValueOnce(res(200, param("reservation_daily_cap_hours", 3, 24, true)) as never);
    fireEvent.click(within(f).getByRole("button", { name: "儲存" }));
    expect(await screen.findByText(NEW_ONLY_SAVED)).toBeTruthy();
    expect(api.PUT).toHaveBeenCalledTimes(2);
  });

  it("小數參數送出數字 0.15", async () => {
    setup();
    vi.mocked(api.PUT).mockResolvedValue(res(200, param("punch_card_fee_rate", 0.15, 1, false)) as never);
    const g = await form("修改計次卡退費手續費比例");
    fireEvent.change(within(g).getByLabelText("計次卡退費手續費比例"), { target: { value: "0.150" } });
    fireEvent.click(within(g).getByRole("button", { name: "儲存" }));
    await waitFor(() => expect(vi.mocked(api.PUT).mock.calls[0][1]).toMatchObject({ body: { value: 0.15 } }));
  });
});

describe("ruleParamsApi", () => {
  const COMMON = "立即生效，既有預約／報名也適用";
  const SUSPEND = "立即生效，之後的違規記點判定使用新值";
  const IMMEDIATE_EXPECTED: Record<string, string> = {
    checkin_window_minutes: COMMON,
    reservation_cancel_refund_days_before: COMMON,
    session_cancel_refund_hours_before: COMMON,
    waitlist_cutoff_hours: COMMON,
    punch_card_fee_rate: "立即生效，已購買的票券退費也適用",
    suspension_threshold: SUSPEND,
    suspension_days: SUSPEND,
  };
  it.each(Object.entries(IMMEDIATE_EXPECTED))("立即生效參數 %s 的說明與儲存提示", (key, text) => {
    expect(effectText({ key, effect: "immediate" })).toBe(text);
    expect(savedText({ key, effect: "immediate" })).toBe(`已儲存，${text}`);
  });
  it.each(["reservation_window_days", "reservation_daily_cap_hours", "payment_deadline_hours"])("只影響新交易參數 %s", (key) => {
    expect(effectText({ key, effect: "new_only" })).toBe("只影響之後建立的交易，既有預約與報名不受影響");
    expect(savedText({ key, effect: "new_only" })).toBe("已儲存，只影響之後建立的交易");
  });
  it("rangeText", () => {
    expect(rangeText({ min: 1, max: 365, integer: true })).toBe("1～365 的整數");
    expect(rangeText({ min: 0, max: 1, integer: false })).toBe("0～1 之間（含）");
  });
  it("parseInput：空白、非數字、Infinity 回 null", () => {
    expect(parseInput(" 7.5 ")).toBe(7.5);
    expect(parseInput("")).toBeNull();
    expect(parseInput("abc")).toBeNull();
    expect(parseInput("Infinity")).toBeNull();
    expect(parseInput("-3")).toBe(-3);
  });
  it("parseInput：不收十六進位、二進位、科學記號", () => {
    for (const t of ["0x10", "0b11", "1e2", "1E-1", "+5", "1,5", "5 6"]) expect(parseInput(t), t).toBeNull();
  });
});
