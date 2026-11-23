// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, useLocation, type To } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { api } from "./api/client";
import { AuthProvider } from "./features/auth/AuthProvider";
import type { Me } from "./features/auth/permissions";

vi.mock("./api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const member: Me = { kind: "member", id: 1, role: null, permissions: ["edit_profile"] };
const staff: Me = { kind: "staff", id: 2, role: "front_desk", permissions: [] };
const profile = {
  id: 1, member_no: "M000388", name: "劉阿杰", birth_date: "1990-05-01",
  phone: "0912345678", email: "a@x.com", category: "general",
};
const res = (status: number, data?: unknown) => ({ data, error: undefined, response: { status } });

/** 依路徑回應：auth/me 為指定身分，members/me 為個人資料，其餘（health、dev clock）回 404。 */
function mockApi(me: Me | null, profileRes: unknown = res(200, profile)) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return me ? res(200, me) : res(401);
    if (path === "/api/v1/members/me") return profileRes;
    return res(404);
  }) as never);
}

function LocationProbe() {
  return <output data-testid="pathname">{useLocation().pathname}</output>;
}

function renderAt(path: string | { pathname: string; state: unknown }) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path as To]}>
        <AuthProvider>
          <LocationProbe />
          <App />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const profileCalls = () =>
  vi.mocked(api.GET).mock.calls.filter((c) => (c[0] as string) === "/api/v1/members/me").length;

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

/** Radix DropdownMenu 在 jsdom 以鍵盤開啟（pointer 事件不可靠）。 */
const openMenu = (trigger: HTMLElement) => fireEvent.keyDown(trigger, { key: "Enter" });

describe("會員殼（走真實路由）", () => {
  it.each(["/", "/m/profile", "/change-password"])("會員在 %s 都有會員殼（名稱、導覽連結、帳號選單含登出）", async (path) => {
    mockApi(member);
    renderAt(path);
    const account = await screen.findByText("劉阿杰（M000388）");
    const nav = screen.getByRole("navigation", { name: "主選單" });
    const hrefs = Array.from(nav.querySelectorAll("a")).map((a) => a.getAttribute("href"));
    expect(hrefs).toEqual(["/m/venues", "/m/courses", "/m/tickets", "/m/records", "/m/notifications", "/m/profile"]);
    openMenu(account.closest("button")!);
    expect(await screen.findByRole("menuitem", { name: "登出" })).toBeTruthy();
    expect(screen.getByRole("menuitem", { name: "個人頁" })).toBeTruthy();
    expect(screen.getByRole("menuitem", { name: "改密碼" })).toBeTruthy();
  });

  it("會員桌面帳號選單：登出呼叫登出 API，個人頁與改密碼會導向對應路由", async () => {
    mockApi(member);
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    renderAt("/");
    const account = (await screen.findByText("劉阿杰（M000388）")).closest("button")!;
    openMenu(account);
    fireEvent.click(await screen.findByRole("menuitem", { name: "個人頁" }));
    await waitFor(() => expect(screen.getByTestId("pathname").textContent).toBe("/m/profile"));
    openMenu(account);
    fireEvent.click(await screen.findByRole("menuitem", { name: "改密碼" }));
    await waitFor(() => expect(screen.getByTestId("pathname").textContent).toBe("/change-password"));
    openMenu(account);
    fireEvent.click(await screen.findByRole("menuitem", { name: "登出" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledWith("/api/v1/auth/logout"));
    expect(await screen.findByRole("link", { name: "登入" })).toBeTruthy();
  });

  it("會員手機底部分頁：QR 連到個人頁；「更多」含課程、購買票券、通知、個人頁、改密碼、登出，登出呼叫登出 API", async () => {
    mockApi(member);
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    renderAt("/");
    await screen.findByText("劉阿杰（M000388）");
    const mobile = screen.getByRole("navigation", { name: "手機主選單" });
    expect(within(mobile).getByRole("link", { name: "QR" }).getAttribute("href")).toBe("/m/profile");
    expect(within(mobile).getByRole("link", { name: "預約" }).getAttribute("href")).toBe("/m/venues");
    const more = within(mobile).getByRole("button", { name: "更多" });
    openMenu(more);
    expect((await screen.findAllByRole("menuitem")).map((m) => m.textContent)).toEqual(["課程", "購買票券", "通知", "個人頁", "改密碼", "登出"]);
    fireEvent.click(screen.getByRole("menuitem", { name: "通知" }));
    await waitFor(() => expect(screen.getByTestId("pathname").textContent).toBe("/m/notifications"));
    openMenu(more);
    fireEvent.click(await screen.findByRole("menuitem", { name: "登出" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledWith("/api/v1/auth/logout"));
  });

  it("身分確認中（/auth/me 載入中）只有 Logo 頁首，沒有登入／註冊；確認後換成會員殼", async () => {
    let resolveMe: (v: unknown) => void = () => undefined;
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return new Promise((r) => (resolveMe = r));
      if (path === "/api/v1/members/me") return res(200, profile);
      return res(404);
    }) as never);
    renderAt("/");
    expect(screen.getByRole("link", { name: "運動中心" })).toBeTruthy();
    expect(screen.queryByRole("link", { name: "登入" })).toBeNull();
    expect(screen.queryByRole("link", { name: "註冊" })).toBeNull();
    expect(screen.queryByRole("navigation", { name: "訪客選單" })).toBeNull();
    resolveMe(res(200, member));
    expect(await screen.findByText("劉阿杰（M000388）")).toBeTruthy();
    expect(screen.queryByRole("link", { name: "登入" })).toBeNull();
  });

  it("帳號選單的「登出」會呼叫登出 API 並導回登入頁", async () => {
    mockApi(staff);
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    renderAt("/");
    fireEvent.click(await screen.findByRole("button", { name: "帳號" }));
    fireEvent.click(screen.getByRole("button", { name: "登出" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledWith("/api/v1/auth/logout"));
    expect(await screen.findByRole("link", { name: "登入" })).toBeTruthy();
  });

  it("/m/profile：頁首與個人頁共用同一次 /members/me 請求", async () => {
    mockApi(member);
    renderAt("/m/profile");
    expect(await screen.findByRole("heading", { name: "個人頁" })).toBeTruthy();
    expect(await screen.findByText("劉阿杰（M000388）")).toBeTruthy();
    expect(screen.getByRole("img", { name: "會員 QR 碼" })).toBeTruthy();
    expect(profileCalls()).toBe(1);
  });

  it("資料載入前先顯示「會員」，不閃錯誤", async () => {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return res(200, member);
      return new Promise(() => undefined);
    }) as never);
    renderAt("/change-password");
    expect(await screen.findByText("會員")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("/m/notifications：會員經真實路由看到通知頁；訪客被導向登入", async () => {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return res(200, member);
      if (path === "/api/v1/members/me") return res(200, profile);
      if (path === "/api/v1/notifications/me") return res(200, []);
      return res(404);
    }) as never);
    renderAt("/m/notifications");
    expect(await screen.findByRole("heading", { name: "通知" })).toBeTruthy();
    expect(await screen.findByText("沒有通知")).toBeTruthy();
    cleanup();
    vi.resetAllMocks();
    mockApi(null);
    renderAt("/m/notifications");
    await waitFor(() => expect(screen.getByTestId("pathname").textContent).toBe("/login"));
  });

  it("/login 與 /register 不帶頁首", async () => {
    mockApi(member);
    renderAt("/login");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByRole("navigation", { name: "手機主選單" })).toBeNull();
    cleanup();
    renderAt("/register");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByRole("navigation", { name: "手機主選單" })).toBeNull();
  });
});

describe("員工殼", () => {
  const admin: Me = { kind: "staff", id: 3, role: "sys_admin", permissions: ["manage_staff", "manage_venue"] };

  it("員工看到員工殼（角色中文名），不呼叫 /members/me、無會員頁首", async () => {
    mockApi(staff);
    renderAt("/change-password");
    expect(await screen.findByText("工作人員")).toBeTruthy();
    expect(screen.queryByRole("navigation", { name: "手機主選單" })).toBeNull();
    expect(screen.getByRole("link", { name: "跳到主要內容" })).toBeTruthy();
    expect(profileCalls()).toBe(0);
  });

  it("側欄只放已存在的功能：無 manage_staff 者沒有任何連結；帳號選單有改密碼與登出", async () => {
    mockApi(staff);
    renderAt("/");
    const nav = await screen.findByRole("navigation", { name: "主選單" });
    expect(nav.querySelectorAll("a")).toHaveLength(0);
    fireEvent.click(screen.getByRole("button", { name: "帳號" }));
    expect(screen.getByRole("link", { name: "改密碼" }).getAttribute("href")).toBe("/change-password");
    expect(screen.getByRole("button", { name: "登出" })).toBeTruthy();
  });

  it("系統管理員的側欄有「場地維護」（/s/venues）與「員工帳號」（/s/staff）", async () => {
    mockApi(admin);
    renderAt("/");
    const nav = await screen.findByRole("navigation", { name: "主選單" });
    const links = Array.from(nav.querySelectorAll("a"));
    expect(links.map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["場地維護", "/s/venues"], ["員工帳號", "/s/staff"]]);
  });

  it("側欄只為具 maintain_member 的角色顯示「會員查詢」（連到 /s/members）", async () => {
    const frontDesk: Me = { kind: "staff", id: 4, role: "front_desk", permissions: ["maintain_member", "register_member"] };
    mockApi(frontDesk);
    renderAt("/");
    const nav = await screen.findByRole("navigation", { name: "主選單" });
    expect(Array.from(nav.querySelectorAll("a")).map((a) => [a.textContent, a.getAttribute("href")])).toEqual([["會員查詢", "/s/members"]]);
    cleanup();
    for (const other of [staff, admin, { ...staff, role: "coach" }, { ...staff, role: "ops_manager" }]) {
      mockApi(other);
      renderAt("/");
      const n = await screen.findByRole("navigation", { name: "主選單" });
      expect(screen.queryByRole("link", { name: "會員查詢" })).toBeNull();
      expect(n).toBeTruthy();
      cleanup();
    }
  });

  it("側欄只為具 review_category 者顯示「身分別審核」（連到 /s/category-review）；無權限者進頁看到無權限", async () => {
    const reviewer: Me = { kind: "staff", id: 5, role: "front_desk", permissions: ["review_category"] };
    mockApi(reviewer);
    renderAt("/");
    const nav = await screen.findByRole("navigation", { name: "主選單" });
    expect(Array.from(nav.querySelectorAll("a")).map((a) => [a.textContent, a.getAttribute("href")])).toEqual([
      ["身分別審核", "/s/category-review"],
    ]);
    cleanup();
    for (const other of [staff, admin, member]) {
      mockApi(other);
      renderAt("/");
      await screen.findByRole("heading", { name: "現在人多嗎？" });
      expect(screen.queryByRole("link", { name: "身分別審核" })).toBeNull();
      cleanup();
    }
    mockApi(admin);
    renderAt("/s/category-review");
    expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
    cleanup();
    mockApi(null);
    renderAt("/s/category-review");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
    cleanup();
    mockApi(reviewer);
    renderAt("/s/category-review");
    expect(await screen.findByRole("heading", { name: "身分別審核", level: 1 })).toBeTruthy();
  });

  it("/s/members：無 maintain_member 者看到無權限，訪客導向登入，工作人員看到會員查詢頁", async () => {
    mockApi(admin);
    renderAt("/s/members");
    expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
    cleanup();
    mockApi(null);
    renderAt("/s/members");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
    cleanup();
    mockApi({ kind: "staff", id: 4, role: "front_desk", permissions: ["maintain_member"] });
    renderAt("/s/members");
    expect(await screen.findByRole("heading", { name: "會員查詢", level: 1 })).toBeTruthy();
  });

  it("登入頁：系統管理員導向員工帳號頁 /s/staff，其他員工維持首頁", async () => {
    mockApi(admin);
    renderAt("/login");
    expect(await screen.findByRole("heading", { name: "員工帳號", level: 1 })).toBeTruthy();
    cleanup();
    mockApi(staff);
    renderAt("/login");
    expect(await screen.findByRole("heading", { name: "運動中心整合管理系統" })).toBeTruthy();
  });

  it("/s/staff：無 manage_staff 者看到無權限，訪客導向登入", async () => {
    mockApi(staff);
    renderAt("/s/staff");
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("沒有權限");
    cleanup();
    mockApi(null);
    renderAt("/s/staff");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
  });
});

describe("付款紀錄路由（走真實路由）", () => {
  const empty = res(200, { items: [], total: 0, limit: 20, offset: 0 });
  function mockWithPayments(me: Me | null) {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return me ? res(200, me) : res(401);
      if (path === "/api/v1/members/me") return res(200, profile);
      if (path === "/api/v1/payments") return empty;
      return res(404);
    }) as never);
  }
  const paymentCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => (c[0] as string) === "/api/v1/payments").length;

  it("/s/payments：無 view_all_payments 者（教練）被擋且不查詢，具權限者（櫃台）看到付款查詢頁，訪客導向登入", async () => {
    mockWithPayments({ kind: "staff", id: 5, role: "coach", permissions: [] });
    renderAt("/s/payments");
    expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
    expect(paymentCalls()).toBe(0);
    cleanup();
    mockWithPayments({ kind: "staff", id: 4, role: "front_desk", permissions: ["view_all_payments"] });
    renderAt("/s/payments");
    expect(await screen.findByRole("heading", { name: "付款查詢", level: 1 })).toBeTruthy();
    cleanup();
    mockWithPayments(null);
    renderAt("/s/payments");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
  });

  it("/s/venues：無 manage_venue 者（櫃台、會員）看到無權限頁，訪客導向登入，具權限者看到場地維護頁", async () => {
    for (const other of [staff, member]) {
      mockApi(other);
      renderAt("/s/venues");
      expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
      expect(screen.queryByRole("heading", { name: "場地維護", level: 1 })).toBeNull();
      cleanup();
    }
    mockApi(null);
    renderAt("/s/venues");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
    cleanup();
    mockApi({ kind: "staff", id: 9, role: "sys_admin", permissions: ["manage_venue"] });
    renderAt("/s/venues");
    expect(await screen.findByRole("heading", { name: "場地維護", level: 1 })).toBeTruthy();
  });

  it("/s/pricing：無 manage_price 者（櫃台、會員）看到無權限頁，訪客導向登入，營運主管看到價格設定頁", async () => {
    for (const other of [staff, member]) {
      mockApi(other);
      renderAt("/s/pricing");
      expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
      expect(screen.queryByRole("heading", { name: "價格設定", level: 1 })).toBeNull();
      cleanup();
    }
    mockApi(null);
    renderAt("/s/pricing");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
    cleanup();
    mockApi({ kind: "staff", id: 9, role: "ops_manager", permissions: ["manage_price"] });
    renderAt("/s/pricing");
    expect(await screen.findByRole("heading", { name: "價格設定", level: 1 })).toBeTruthy();
  });

  it("/s/ticket-types：無 manage_ticket_type 者看到無權限頁，訪客導向登入，營運主管看到票種設定頁", async () => {
    for (const other of [staff, member]) {
      mockApi(other);
      renderAt("/s/ticket-types");
      expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
      expect(screen.queryByRole("heading", { name: "票種設定", level: 1 })).toBeNull();
      cleanup();
    }
    mockApi(null);
    renderAt("/s/ticket-types");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
    cleanup();
    mockApi({ kind: "staff", id: 9, role: "ops_manager", permissions: ["manage_ticket_type"] });
    renderAt("/s/ticket-types");
    expect(await screen.findByRole("heading", { name: "票種設定", level: 1 })).toBeTruthy();
  });

  it("/s/courses：無 manage_course 者看到無權限頁，訪客導向登入，營運主管看到課程設定頁", async () => {
    for (const other of [staff, member]) {
      mockApi(other);
      renderAt("/s/courses");
      expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
      expect(screen.queryByRole("heading", { name: "課程設定", level: 1 })).toBeNull();
      cleanup();
    }
    mockApi(null);
    renderAt("/s/courses");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
    cleanup();
    mockApi({ kind: "staff", id: 9, role: "ops_manager", permissions: ["manage_course"] });
    renderAt("/s/courses");
    expect(await screen.findByRole("heading", { name: "課程設定", level: 1 })).toBeTruthy();
  });

  it("/m/venues：無 reserve 者（員工、缺權限的會員）看到無權限頁，訪客導向登入，具權限的會員看到預約場地頁", async () => {
    for (const other of [staff, member]) {
      mockApi(other);
      renderAt("/m/venues");
      expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
      expect(screen.queryByRole("heading", { name: "預約場地", level: 1 })).toBeNull();
      cleanup();
    }
    mockApi(null);
    renderAt("/m/venues");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
    cleanup();
    mockApi({ ...member, permissions: ["edit_profile", "reserve"] });
    renderAt("/m/venues");
    expect(await screen.findByRole("heading", { name: "預約場地", level: 1 })).toBeTruthy();
  });

  it("/m/tickets：無 buy_ticket 者看到無權限頁，訪客導向登入，具權限的會員看到購買票券頁", async () => {
    for (const other of [staff, member]) {
      mockApi(other);
      renderAt("/m/tickets");
      expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
      expect(screen.queryByRole("heading", { name: "購買票券", level: 1 })).toBeNull();
      cleanup();
    }
    mockApi(null);
    renderAt("/m/tickets");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
    cleanup();
    mockApi({ ...member, permissions: ["edit_profile", "buy_ticket"] });
    renderAt("/m/tickets");
    expect(await screen.findByRole("heading", { name: "購買票券", level: 1 })).toBeTruthy();
  });

  it("/m/courses：無 enroll 者看到無權限頁，訪客導向登入，具權限的會員看到課程場次頁（Story 8.3）", async () => {
    for (const other of [staff, member]) {
      mockApi(other);
      renderAt("/m/courses");
      expect((await screen.findByRole("alert")).textContent).toContain("沒有權限");
      expect(screen.queryByRole("heading", { name: "課程場次", level: 1 })).toBeNull();
      cleanup();
    }
    mockApi(null);
    renderAt("/m/courses");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
    cleanup();
    mockApi({ ...member, permissions: ["edit_profile", "enroll"] });
    renderAt("/m/courses");
    expect(await screen.findByRole("heading", { name: "課程場次", level: 1 })).toBeTruthy();
  });

  it("/m/records：會員看到我的紀錄與「付款紀錄」分頁，訪客導向登入", async () => {
    mockWithPayments({ kind: "member", id: 1, role: null, permissions: ["view_own_payments"] });
    renderAt("/m/records");
    expect(await screen.findByRole("heading", { name: "我的紀錄", level: 1 })).toBeTruthy();
    expect(await screen.findByRole("tab", { name: "付款紀錄" })).toBeTruthy();
    expect(await screen.findByText("尚無付款紀錄")).toBeTruthy();
    cleanup();
    mockWithPayments(null);
    renderAt("/m/records");
    expect(await screen.findByRole("heading", { name: "登入" })).toBeTruthy();
  });
});

describe("首頁待繳費區的權限", () => {
  const reservationCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => (c[0] as string) === "/api/v1/reservations/me").length;
  const pendingRow = {
    id: 7, status: "pending_payment", venue: { id: 1, name: "羽球場A" }, use_date: "2026-11-06",
    start_at: "2026-11-06T09:00:00+08:00", end_at: "2026-11-06T10:00:00+08:00", amount_payable: 200,
    cancel_reason: null, payment_deadline: "2026-11-05T20:00:00+08:00", server_now: "2026-11-05T10:00:00+08:00",
    checkin_window_minutes: null,
  };
  function mockHome(me: Me) {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return res(200, me);
      if (path === "/api/v1/members/me") return res(200, profile);
      if (path === "/api/v1/reservations/me") return res(200, [pendingRow]);
      return res(404);
    }) as never);
  }

  it("有 reserve 的會員在首頁看到待繳費區；無 reserve 的會員與員工看不到且不查詢預約", async () => {
    mockHome({ ...member, permissions: ["reserve"] });
    renderAt("/");
    expect(await screen.findByRole("region", { name: /待繳費/ })).toBeTruthy();
    cleanup();
    vi.mocked(api.GET).mockClear();
    for (const other of [member, staff]) {
      mockHome(other);
      renderAt("/");
      await screen.findByRole("heading", { name: "現在人多嗎？" });
      expect(screen.queryByRole("region", { name: /待繳費/ })).toBeNull();
      expect(reservationCalls()).toBe(0);
      cleanup();
    }
  });
});

describe("即時在場人數的掛載（走真實路由）", () => {
  const venues = [
    { venue_id: 1, name: "健身房", current: 42, capacity: 60 },
    { venue_id: 2, name: "泳池", current: 0, capacity: 40 },
  ];
  function mockWithOccupancy(me: Me | null) {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return me ? res(200, me) : res(401);
      if (path === "/api/v1/members/me") return res(200, profile);
      if (path === "/api/v1/venues/occupancy") return { data: venues, error: undefined, response: { ok: true, status: 200 } };
      return res(404);
    }) as never);
  }

  it("會員殼頁首有 chip 與唯一的 polite 狀態區，首頁另有在場人數區塊", async () => {
    mockWithOccupancy(member);
    renderAt("/");
    await screen.findByText("劉阿杰（M000388）");
    const chip = await screen.findByTestId("occupancy-chip");
    expect(within(chip).getByText("42／60")).toBeTruthy();
    // LocationProbe 的 <output> 也有 status 角色，所以只數 polite 區域
    expect(document.querySelectorAll('[role="status"][aria-live="polite"]')).toHaveLength(1);
    expect(screen.getByRole("heading", { name: "現在人多嗎？" })).toBeTruthy();
  });

  it("會員殼斷點為 lg（1024px）：桌面導覽與並列 chip 在 lg 以上，底部分頁與按鈕在 lg 以下，導覽文字不換行", async () => {
    mockWithOccupancy(member);
    renderAt("/");
    await screen.findByText("劉阿杰（M000388）");
    const nav = screen.getByRole("navigation", { name: "主選單" });
    expect(nav.className).toContain("lg:flex");
    expect(nav.className).toContain("whitespace-nowrap");
    expect(nav.className).not.toMatch(/\b(sm|md):flex/);
    expect(screen.getByRole("navigation", { name: "手機主選單" }).className).toContain("lg:hidden");
    const chip = await screen.findByTestId("occupancy-chip");
    expect(within(chip).getByTestId("occupancy-desktop").className).toContain("lg:flex");
    expect(within(chip).getByTestId("occupancy-compact").className).toContain("lg:hidden");
    expect(chip.parentElement?.innerHTML ?? "").not.toMatch(/\bsm:(flex|hidden|inline)\b/);
  });

  it("訪客首頁有在場人數區塊，頁首沒有 chip", async () => {
    mockWithOccupancy(null);
    renderAt("/");
    expect(await screen.findByRole("heading", { name: "現在人多嗎？" })).toBeTruthy();
    expect(await screen.findByText("42／60")).toBeTruthy();
    expect(screen.queryByTestId("occupancy-chip")).toBeNull();
  });
});

describe("非會員的帳號列", () => {
  it("訪客在首頁只有註冊與登入，且不呼叫 /members/me", async () => {
    mockApi(null);
    renderAt("/");
    expect(await screen.findByRole("link", { name: "登入" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "註冊" })).toBeTruthy();
    expect(profileCalls()).toBe(0);
  });
});

describe("登入後導回來源頁（from）", () => {
  const admin: Me = { kind: "staff", id: 3, role: "sys_admin", permissions: ["manage_staff"] };
  const frontDesk: Me = { kind: "staff", id: 2, role: "front_desk", permissions: ["maintain_member", "register_member"] };
  const at = (from: string) => ({ pathname: "/login", state: { from } });
  const pathname = () => screen.getByTestId("pathname").textContent;

  it("管理員頁（/s/staff）的 from 被工作人員登入：導到落地頁，不是無權限頁", async () => {
    mockApi(frontDesk);
    renderAt(at("/s/staff"));
    await waitFor(() => expect(pathname()).toBe("/"));
    expect(screen.queryByText("您沒有權限檢視此頁面")).toBeNull();
  });

  it("能進入該頁時仍導回 from（管理員回 /s/staff、工作人員回 /s/members）", async () => {
    mockApi(admin);
    renderAt(at("/s/staff"));
    await waitFor(() => expect(pathname()).toBe("/s/staff"));
    cleanup();
    mockApi(frontDesk);
    renderAt(at("/s/members"));
    await waitFor(() => expect(pathname()).toBe("/s/members"));
  });

  it("會員不導到 /s/ 開頭的頁面、員工不導到 /m/ 開頭的頁面", async () => {
    mockApi(member);
    renderAt(at("/s/members"));
    await waitFor(() => expect(pathname()).toBe("/"));
    cleanup();
    mockApi(frontDesk);
    renderAt(at("/m/profile"));
    await waitFor(() => expect(pathname()).toBe("/"));
  });

  it("沒有權限鍵要求的頁面（/change-password）任何登入者都導回", async () => {
    mockApi(staff);
    renderAt(at("/change-password"));
    await waitFor(() => expect(pathname()).toBe("/change-password"));
  });
});

describe("RequireAuth 無權限頁", () => {
  it("顯示「回到首頁」連結，連到該身分的落地頁", async () => {
    const admin: Me = { kind: "staff", id: 3, role: "sys_admin", permissions: ["manage_staff"] };
    mockApi(admin);
    renderAt("/s/members"); // 管理員沒有 maintain_member
    expect(await screen.findByText("您沒有權限檢視此頁面")).toBeTruthy();
    expect(screen.getByRole("link", { name: "回到首頁" }).getAttribute("href")).toBe("/s/staff");
  });

  it("沒有管理權限的員工：回到首頁連到 /", async () => {
    mockApi(staff);
    renderAt("/s/staff");
    expect(await screen.findByText("您沒有權限檢視此頁面")).toBeTruthy();
    expect(screen.getByRole("link", { name: "回到首頁" }).getAttribute("href")).toBe("/");
  });
});
