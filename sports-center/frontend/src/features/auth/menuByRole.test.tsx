// @vitest-environment jsdom
// Story 2.8：各身分登入後的選單（員工側欄、會員頁首）與 /auth/me 回傳的 permissions 一致。
//
// 隱藏按鈕不是安全邊界，伺服器端才是：本檔只驗證「顯示」；真正的權限由後端 tests/integration/test_permission_matrix.py 逐端點驗證。
// 前端不複製權限表：下方 ME 只是各角色登入時 /auth/me 會回的資料（fixture，來源為後端 permissions.py），
// 預期選單則由 ROUTE_PERMISSION（路由→所需權限鍵）與 fixture 的 permissions 推導。
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../../App";
import { api } from "../../api/client";
import { AuthProvider } from "./AuthProvider";
import type { Me } from "./permissions";
import { ROUTE_PERMISSION } from "./routeAccess";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const staff = (id: number, role: string, permissions: string[]): Me => ({ kind: "staff", id, role, permissions });
const ME: Record<string, Me> = {
  member: {
    kind: "member", id: 1, role: null,
    permissions: ["buy_ticket", "edit_profile", "enroll", "request_refund", "reserve", "view_occupancy", "view_own_payments"],
  },
  front_desk: staff(2, "front_desk", [
    "cancel_reservation_for_member", "entry_scan", "maintain_member", "refund_ticket_for_member", "register_member",
    "review_category", "revoke_violation", "sell_ticket", "venue_checkin", "view_all_payments", "view_occupancy",
  ]),
  coach: staff(3, "coach", ["take_attendance", "view_occupancy", "view_own_schedule", "view_roster"]),
  ops_manager: staff(4, "ops_manager", [
    "manage_course", "manage_price", "manage_rule_params", "manage_ticket_type", "revoke_violation",
    "view_all_payments", "view_dashboard", "view_occupancy",
  ]),
  sys_admin: staff(5, "sys_admin", ["manage_staff", "manage_venue", "view_occupancy"]),
};

// 員工側欄：路徑 → 顯示文字（所需權限鍵取自 ROUTE_PERMISSION）。新增側欄項目時在此補一列。
const STAFF_NAV: [path: keyof typeof ROUTE_PERMISSION, label: string][] = [
  ["/s/dashboard", "營運儀表板"],
  ["/s/members", "會員查詢"],
  ["/s/category-review", "身分別審核"],
  ["/s/checkin", "場地點交"],
  ["/s/entry", "刷卡入場／離場"],
  ["/s/tickets", "櫃台售票"],
  ["/s/payments", "付款查詢"],
  ["/s/violations", "違規撤銷"],
  ["/s/venues", "場地維護"],
  ["/s/pricing", "價格設定"],
  ["/s/ticket-types", "票種設定"],
  ["/s/rule-params", "規則參數"],
  ["/s/courses", "課程設定"],
  ["/s/schedule", "我的課表"],
  ["/s/staff", "員工帳號"],
];

const res = (status: number, data?: unknown) => ({ data, error: undefined, response: { status } });

function renderApp(me: Me | null) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return me ? res(200, me) : res(401);
    if (path === "/api/v1/members/me") {
      return res(200, { id: 1, member_no: "M000001", name: "測試會員", birth_date: "1990-01-01", phone: "0912345678", email: "a@x.com", category: "general" });
    }
    return res(404);
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={["/change-password"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const links = (nav: HTMLElement) => Array.from(nav.querySelectorAll("a")).map((a) => [a.textContent, a.getAttribute("href")]);

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("員工側欄：只顯示該角色 permissions 內的項目", () => {
  it.each(["front_desk", "coach", "ops_manager", "sys_admin"])("%s", async (role) => {
    const me = ME[role];
    renderApp(me);
    const nav = await screen.findByRole("navigation", { name: "主選單" });
    expect(screen.getAllByRole("navigation", { name: "主選單" })).toHaveLength(1); // （選單開啟前）只有會員殼自己的主選單，沒有另一個員工側欄
    const expected = STAFF_NAV.filter(([path]) => me.permissions.includes(ROUTE_PERMISSION[path])).map(([path, label]) => [label, path]);
    expect(links(nav)).toEqual(expected);
    // 沒有會員頁首
    expect(screen.queryByRole("navigation", { name: "手機主選單" })).toBeNull();
  });

  it("各角色實際看到的項目（人工可讀的對照，防止 fixture 與 ROUTE_PERMISSION 同時改壞）", async () => {
    const shown: Record<string, string[]> = {};
    for (const role of ["front_desk", "coach", "ops_manager", "sys_admin"]) {
      renderApp(ME[role]);
      const nav = await screen.findByRole("navigation", { name: "主選單" });
      shown[role] = links(nav).map(([label]) => label as string);
      cleanup();
    }
    expect(shown).toEqual({
      front_desk: ["會員查詢", "身分別審核", "場地點交", "刷卡入場／離場", "櫃台售票", "付款查詢", "違規撤銷"],
      coach: ["我的課表"],
      ops_manager: ["營運儀表板", "付款查詢", "違規撤銷", "價格設定", "票種設定", "規則參數", "課程設定"],
      sys_admin: ["場地維護", "員工帳號"],
    });
  });
});

describe("會員頁首與訪客帳號列", () => {
  it("會員只有會員功能：通知（純文字、無徽章）、QR、帳號選單（個人頁、改密碼、登出）；沒有員工側欄", async () => {
    renderApp(ME.member);
    const nav = await screen.findByRole("navigation", { name: "主選單" });
    // EXPERIENCE.md 順序：預約場地｜課程｜購買票券｜我的紀錄｜通知｜QR
    expect(links(nav)).toEqual([["預約場地", "/m/venues"], ["課程", "/m/courses"], ["購買票券", "/m/tickets"], ["我的紀錄", "/m/records"], ["通知", "/m/notifications"], ["QR", "/m/profile"]]);
    // 手機底部分頁：5 欄（首頁尚無頁面而留空，預約在其右），QR 在正中央，我的紀錄在其右，最右是「更多」
    const mobile = screen.getByRole("navigation", { name: "手機主選單" });
    expect(links(mobile).map(([label]) => label)).toEqual(["預約", "QR", "我的紀錄"]);
    expect(mobile.className).toContain("grid-cols-5");
    expect(screen.getByRole("link", { name: "通知" }).textContent).toBe("通知"); // 沒有未讀數字或徽章
    fireEvent.keyDown(await screen.findByRole("button", { name: /測試會員/ }), { key: "Enter" });
    expect(await screen.findByRole("menuitem", { name: "登出" })).toBeTruthy();
    expect(screen.getByRole("menuitem", { name: "個人頁" })).toBeTruthy();
    expect(screen.getByRole("menuitem", { name: "改密碼" })).toBeTruthy();
    expect(nav.querySelector('a[href^="/s/"]')).toBeNull(); // 沒有員工側欄的連結
    // 會員殼的「QR」由 edit_profile 決定（與 ROUTE_PERMISSION["/m/profile"] 一致）
    expect(ME.member.permissions).toContain(ROUTE_PERMISSION["/m/profile"]);
  });

  it("訪客只有註冊與登入，沒有任何功能選單", async () => {
    renderApp(null);
    expect(await screen.findByRole("link", { name: "登入" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "註冊" })).toBeTruthy();
    expect(screen.queryByRole("navigation", { name: "主選單" })).toBeNull();
    expect(screen.queryByRole("navigation", { name: "手機主選單" })).toBeNull();
  });
});
