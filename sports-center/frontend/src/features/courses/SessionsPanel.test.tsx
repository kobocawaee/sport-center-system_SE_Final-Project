// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import CoursesPage from "./CoursesPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const om: Me = { kind: "staff", id: 1, role: "ops_manager", permissions: ["manage_course"] };
const course = {
  id: 1, name: "瑜珈入門", coach_id: 20, coach_name: "教練一", classroom_id: 30, classroom_name: "韻律教室",
  seat_limit: 2, price: 400, description: null, status: "active", created_at: "2026-11-18T10:00:00+08:00",
};
const session = (id: number, h: number, status = "open") => ({
  id, course_id: 1, course_name: "瑜珈入門", coach_id: 20, coach_name: "教練一", classroom_id: 30, classroom_name: "韻律教室",
  session_date: "2026-11-20", start_at: `2026-11-20T${h}:00:00+08:00`, end_at: `2026-11-20T${h + 1}:00:00+08:00`, status,
});
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });

function setup(sessions: unknown[]) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, om);
    if (path === "/api/v1/venues") return res(200, []);
    if (path === "/api/v1/coaches") return res(200, []);
    if (path === "/api/v1/sessions") return res(200, sessions);
    return res(200, [course]);
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <CoursesPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function openPanel() {
  fireEvent.click(await screen.findByRole("button", { name: "場次：瑜珈入門" }));
  return screen.findByRole("region", { name: /場次：瑜珈入門/ });
}

function fillSlot(panel: HTMLElement, date: string, start: string, end: string) {
  fireEvent.change(within(panel).getByLabelText("日期"), { target: { value: date } });
  fireEvent.change(within(panel).getByLabelText("開始時間"), { target: { value: start } });
  fireEvent.change(within(panel).getByLabelText("結束時間"), { target: { value: end } });
}

describe("SessionsPanel（Story 8.2）", () => {
  beforeEach(() => {
    vi.mocked(api.POST).mockReset();
  });
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("以 course_id 取場次；開課 success／停課 danger 徽章；只有開課場次有「停課」鈕", async () => {
    setup([session(7, 10), session(8, 12, "cancelled")]);
    const panel = await openPanel();
    const table = await within(panel).findByRole("table", { name: "場次列表" });
    expect(within(table).getByText("開課", { selector: "span" }).className).toContain("bg-success-tint");
    expect(within(table).getByText("停課", { selector: "span" }).className).toContain("bg-danger-tint");
    expect(within(table).getAllByRole("button", { name: /^停課：/ })).toHaveLength(1);
    expect(within(table).getByText("2026/11/20 10:00–11:00")).toBeTruthy();
    expect(vi.mocked(api.GET).mock.calls.find((c) => c[0] === "/api/v1/sessions")?.[1]).toEqual({ params: { query: { course_id: 1 } } });
  });

  it("空清單顯示「尚無資料」與「新增」", async () => {
    setup([]);
    const panel = await openPanel();
    expect((await within(panel).findByText(/尚無資料/)).textContent).toContain("新增");
  });

  it("排定：缺漏行內錯誤不送出；填妥後以台北時間 +08:00 送出", async () => {
    setup([]);
    vi.mocked(api.POST).mockResolvedValue(res(201, session(9, 10)) as never);
    const panel = await openPanel();
    const form = within(panel).getByRole("form", { name: "排定場次" });
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    expect(await within(form).findByText("請選擇日期")).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();
    fillSlot(panel, "2026-11-20", "10:00", "11:00");
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/v1/courses/{course_id}/sessions", {
        params: { path: { course_id: 1 } },
        body: { start_at: "2026-11-20T10:00:00+08:00", end_at: "2026-11-20T11:00:00+08:00" },
      }),
    );
    expect((await within(panel).findByText(/已排定：/)).textContent).toContain("已排定：2026/11/20 10:00–11:00");
  });

  it("排定衝突 409：列出衝突場次與「請調整場次時間後再儲存。」", async () => {
    setup([]);
    vi.mocked(api.POST).mockResolvedValue(
      fail(409, "COURSE_SCHEDULE_CONFLICT", {
        sessions: [{ id: 5, course_id: 2, course_name: "飛輪", start_at: "2026-11-20T10:00:00+08:00", end_at: "2026-11-20T11:00:00+08:00", reason: "classroom" }],
      }) as never,
    );
    const panel = await openPanel();
    fillSlot(panel, "2026-11-20", "10:30", "11:30");
    fireEvent.click(within(panel).getByRole("button", { name: "新增" }));
    expect((await within(panel).findByRole("alert")).textContent).toContain("場次時間衝突");
    expect(within(panel).getByText("請調整場次時間後再儲存。")).toBeTruthy();
    const items = within(within(panel).getByRole("list", { name: "衝突場次" })).getAllByRole("listitem");
    expect(items.map((i) => i.textContent)).toEqual(["2026/11/20 10:00–11:00　飛輪（教室衝突）"]);
  });

  it("超出營業時間 422：顯示開放時間，不帶「整點」建議行", async () => {
    setup([]);
    vi.mocked(api.POST).mockResolvedValue(fail(422, "OUTSIDE_OPENING_HOURS", { open_time: "08:00", close_time: "22:00" }) as never);
    const panel = await openPanel();
    fillSlot(panel, "2026-11-20", "07:00", "08:00");
    fireEvent.click(within(panel).getByRole("button", { name: "新增" }));
    const alert = await within(panel).findByRole("alert");
    expect(alert.textContent).toContain("所選時段不在開放時間內（開放 08:00–22:00）");
    expect(alert.textContent).not.toContain("整點");
  });

  it("停課：AlertDialog 標題「停課」、預設焦點在「返回」、確認後呼叫 cancel", async () => {
    setup([session(7, 10)]);
    vi.mocked(api.POST).mockResolvedValue(res(200, session(7, 10, "cancelled")) as never);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole("button", { name: /^停課：/ }));
    const dialog = await screen.findByRole("alertdialog", { name: "停課" });
    expect(within(dialog).getByText(/停課後無法復原。/)).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(within(dialog).getByRole("button", { name: "返回" })));
    fireEvent.click(within(dialog).getByRole("button", { name: "確認停課" }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/v1/sessions/{session_id}/cancel", { params: { path: { session_id: 7 } } }),
    );
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  });

  it("停課對話框的 aria-describedby 指到存在的元素，可及描述含「停課後無法復原」", async () => {
    setup([session(7, 10)]);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole("button", { name: /^停課：/ }));
    const dialog = await screen.findByRole("alertdialog", { name: "停課" });
    // 專案未裝 jest-dom（toHaveAccessibleDescription），改為手動解析 aria-describedby 的 id
    const ids = (dialog.getAttribute("aria-describedby") ?? "").split(/\s+/).filter(Boolean);
    expect(ids.length).toBeGreaterThan(0);
    const description = ids.map((id) => document.getElementById(id)?.textContent ?? "").join(" ");
    expect(description).toMatch(/停課後無法復原/);
  });

  it("停課對話顯示受影響人數與退款總額（後端值）；面板列出已報名與候補人數", async () => {
    setup([{ ...session(7, 10), enrolled_count: 2, waitlist_count: 1, pending_count: 1, refundable_total: 800 }]);
    const panel = await openPanel();
    expect(await within(panel).findByText("已報名 2／候補 1")).toBeTruthy();
    fireEvent.click(within(panel).getByRole("button", { name: /^停課：/ }));
    const dialog = await screen.findByRole("alertdialog", { name: "停課" });
    expect(within(dialog).getByText(/將取消 4 筆報名（已報名 2、候補 1、待繳費 1），退款總額 NT\$ 800/)).toBeTruthy();
    expect(within(dialog).getByText(/已報名者全額退款，候補與待繳費者不需退款，將通知受影響會員/)).toBeTruthy();
  });

  it("停課遇 SESSION_STARTED：用停課專屬文案「場次已開始，無法停課」，不帶報名用的建議行", async () => {
    setup([session(7, 10)]);
    vi.mocked(api.POST).mockResolvedValue(fail(422, "SESSION_STARTED") as never);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole("button", { name: /^停課：/ }));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認停課" }));
    const alert = await within(dialog).findByRole("alert");
    expect(alert.textContent).toBe("場次已開始，無法停課");
  });

  it("停課遇 SESSION_ENROLLMENT_CHANGED：對話保持開啟、顯示訊息並重新載入場次清單", async () => {
    setup([session(7, 10)]);
    vi.mocked(api.POST).mockResolvedValue(fail(409, "SESSION_ENROLLMENT_CHANGED") as never);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole("button", { name: /^停課：/ }));
    const dialog = await screen.findByRole("alertdialog");
    const before = vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/sessions").length;
    fireEvent.click(within(dialog).getByRole("button", { name: "確認停課" }));
    expect((await within(dialog).findByRole("alert")).textContent).toBe("報名狀況剛有變動，請重新確認後再停課");
    await waitFor(() => expect(vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/sessions").length).toBeGreaterThan(before));
    expect(screen.getByRole("alertdialog")).toBeTruthy();
  });

  it("停課按返回不送出", async () => {
    setup([session(7, 10)]);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole("button", { name: /^停課：/ }));
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("停課被拒（已停課）：對話保持開啟、就地 role=alert 顯示「這個場次已停課」並取得焦點、可再按", async () => {
    setup([session(7, 10)]);
    vi.mocked(api.POST).mockResolvedValue(fail(409, "SESSION_ALREADY_CANCELLED") as never);
    const panel = await openPanel();
    fireEvent.click(await within(panel).findByRole("button", { name: /^停課：/ }));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認停課" }));
    const alert = await within(dialog).findByRole("alert");
    expect(alert.textContent).toBe("這個場次已停課");
    await waitFor(() => expect(document.activeElement).toBe(alert));
    expect((within(dialog).getByRole("button", { name: "確認停課" }) as HTMLButtonElement).disabled).toBe(false);
    expect(screen.getByRole("alertdialog")).toBeTruthy();
  });
});
