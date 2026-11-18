// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import NotificationsPage from "./NotificationsPage";
import { AVAILABLE_TARGETS, NOTIFICATION_TARGETS, notificationLink } from "./notificationTargets";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const member: Me = { kind: "member", id: 1, role: null, permissions: ["edit_profile"] };
const staff: Me = { kind: "staff", id: 2, role: "front_desk", permissions: ["maintain_member"] };
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });

function mockGet(me: Me | null, listRes: unknown) {
  vi.mocked(api.GET).mockImplementation((async (path: string) =>
    path === "/api/v1/auth/me" ? (me ? res(200, me) : res(401)) : listRes) as never);
}

function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <NotificationsPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const items = [
  { id: 3, event_type: "waitlist_promoted", content: "已遞補，請於 2026/11/19 19:00 前完成繳費", created_at: "2026-11-14T10:00:00+08:00" },
  { id: 2, event_type: "violation_recorded", content: "您因未到場被記違規 1 點", created_at: "2026-11-13T10:00:00+08:00" },
  { id: 1, event_type: "future_event", content: "未知事件內文", created_at: "2026-11-12T10:00:00+08:00" },
];

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("NotificationsPage", () => {
  it("依後端順序（新到舊）列出內文與時間；沒有未讀徽章", async () => {
    mockGet(member, res(200, items));
    setup();
    expect(await screen.findByText(items[0].content)).toBeTruthy();
    const rows = screen.getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(rows).toHaveLength(3);
    expect(rows[0]).toContain("已遞補");
    expect(rows[0]).toContain("2026/11/14");
    expect(rows[2]).toContain("未知事件內文");
    expect(screen.queryByText(/未讀/)).toBeNull();
  });

  it("違規分頁已建立：violation_recorded 可點擊並前往 /m/records?tab=violations；目標頁尚未建立的事件與未知事件仍是純文字", async () => {
    mockGet(member, res(200, items));
    setup();
    await screen.findByText(items[0].content);
    const links = screen.queryAllByRole("link");
    expect(links).toHaveLength(1);
    expect(links[0].textContent).toContain(items[1].content);
    expect(links[0].getAttribute("href")).toBe("/m/records?tab=violations");
  });

  it("空清單顯示提示文字", async () => {
    mockGet(member, res(200, []));
    setup();
    expect(await screen.findByText("沒有通知")).toBeTruthy();
    expect(screen.queryByRole("list")).toBeNull();
  });

  it("載入失敗顯示錯誤訊息", async () => {
    mockGet(member, res(500, undefined, { error: { code: "INTERNAL_ERROR", message: "x", details: {} } }));
    setup();
    expect((await screen.findByRole("alert")).textContent).toContain("系統發生錯誤");
  });

  it("員工看到無權限訊息，且不呼叫通知 API", async () => {
    mockGet(staff, res(403));
    setup();
    expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
    await new Promise((r) => setTimeout(r, 20)); // 讓任何誤發的 query 有機會送出，再做否定斷言
    const paths = vi.mocked(api.GET).mock.calls.map((c) => c[0] as string);
    expect(paths).not.toContain("/api/v1/notifications/me");
  });

  it("session 失效（UNAUTHENTICATED）：不顯示錯誤，並呼叫登出", async () => {
    mockGet(member, res(401, undefined, { error: { code: "UNAUTHENTICATED", message: "x", details: {} } }));
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    setup();
    await waitFor(() => expect(api.POST).toHaveBeenCalledWith("/api/v1/auth/logout"));
    // 不顯示「未登入」錯誤；登出後身分清空，實際應用由 RequireAuth 導回 /login（此處單獨掛頁面，沒有 RequireAuth）
    expect(screen.queryByText(/未登入|請先登入/)).toBeNull();
  });

  it("午夜時間顯示 00:05，不是 24:05", async () => {
    mockGet(member, res(200, [{ id: 1, event_type: "x", content: "內文", created_at: "2026-11-14T00:05:00+08:00" }]));
    setup();
    await screen.findByText("內文");
    const t = screen.getByRole("listitem").textContent ?? "";
    expect(t).toContain("00:05");
    expect(t).not.toContain("24:05");
  });
});

describe("notificationLink（事件 → 對應頁面）", () => {
  it("七種事件都有對照目標，且對照表符合 EXPERIENCE.md", () => {
    expect(NOTIFICATION_TARGETS).toEqual({
      waitlist_promoted: "/m/records/enrollments",
      promotion_expired: "/m/records/enrollments",
      waitlist_cancelled: "/m/records/enrollments",
      session_cancelled: "/m/records/enrollments",
      reservation_venue_closed: "/m/records?tab=reservations",
      violation_recorded: "/m/records?tab=violations",
      suspension_started: "/m/records?tab=violations",
    });
  });

  it("場地預約與違規分頁已建立 → reservation_venue_closed、violation_recorded、suspension_started 可點擊，其餘回 null", () => {
    expect([...AVAILABLE_TARGETS]).toEqual(["/m/records?tab=reservations", "/m/records?tab=violations"]);
    const clickable = new Set(["reservation_venue_closed", "violation_recorded", "suspension_started"]);
    for (const t of Object.keys(NOTIFICATION_TARGETS)) {
      expect(notificationLink(t)).toBe(clickable.has(t) ? NOTIFICATION_TARGETS[t] : null);
    }
  });

  it("目標頁建立後（加入 available）對應事件變為可點擊；未知事件與原型鍵仍為 null", () => {
    const available = new Set(["/m/records/enrollments"]);
    expect(notificationLink("waitlist_promoted", available)).toBe("/m/records/enrollments");
    expect(notificationLink("session_cancelled", available)).toBe("/m/records/enrollments");
    expect(notificationLink("violation_recorded", available)).toBeNull();
    expect(notificationLink("unknown", available)).toBeNull();
    expect(notificationLink("toString", available)).toBeNull();
    expect(notificationLink("__proto__", available)).toBeNull();
  });
});
