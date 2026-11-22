// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../../App";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import { COURSES, VENUES } from "./homeContent";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const member: Me = { kind: "member", id: 1, role: null, permissions: ["edit_profile"] };
const res = (status: number, data?: unknown) => ({ data, error: undefined, response: { status, ok: status < 400 } });
const venues = [
  { venue_id: 1, name: "健身房", current: 18, capacity: 60 },
  { venue_id: 2, name: "泳池", current: 40, capacity: 40 },
];

function mock(me: Me | null) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return me ? res(200, me) : res(401);
    if (path === "/api/v1/members/me")
      return res(200, { id: 1, member_no: "M000388", name: "劉阿杰", birth_date: "1990-05-01", phone: "0912345678", email: "a@x.com", category: "general" });
    if (path === "/api/v1/venues/occupancy") return res(200, venues);
    return res(404);
  }) as never);
}

function renderHome() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("訪客首頁", () => {
  it("依序有主視覺、在場人數、場館、課程、三步驟、營業資訊、橫幅與頁尾", async () => {
    mock(null);
    const { container } = renderHome();
    expect(await screen.findByRole("heading", { level: 1, name: /在家附近運動/ })).toBeTruthy();
    const order = ["現在人多嗎？", "場館設施", "熱門課程", "第一次來？三步驟開始", "營業資訊", "準備好動起來了嗎？"];
    const heads = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(heads).toEqual(order);
    for (const v of VENUES) expect(screen.getByRole("heading", { level: 3, name: new RegExp(v.name) })).toBeTruthy();
    for (const c of COURSES) expect(screen.getByRole("link", { name: c.name })).toBeTruthy();
    expect(container.querySelector("footer")).toBeTruthy();
    expect(await screen.findByText("18／60")).toBeTruthy();
    expect(screen.getByText("已滿")).toBeTruthy();
  });

  it("CTA：註冊導向 /register、看看場館為頁內錨點；課程卡與查看全部課程導向 /register", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    expect(screen.getByRole("link", { name: "免費註冊會員" }).getAttribute("href")).toBe("/register");
    expect(screen.getByRole("link", { name: "看看場館" }).getAttribute("href")).toBe("#venues");
    expect(document.getElementById("venues")).toBeTruthy();
    expect(screen.getByRole("link", { name: "查看全部課程" }).getAttribute("href")).toBe("/register");
    for (const c of COURSES) expect(screen.getByRole("link", { name: c.name }).getAttribute("href")).toBe("/register");
    expect(screen.getByRole("link", { name: "立即註冊" }).getAttribute("href")).toBe("/register");
  });

  it("畫面上沒有「後端狀態」「API」「資料庫」，也不呼叫 health", async () => {
    mock(null);
    const { container } = renderHome();
    await screen.findByRole("heading", { level: 1 });
    for (const t of ["後端狀態", "API", "資料庫"]) expect(container.textContent).not.toContain(t);
    expect(vi.mocked(api.GET).mock.calls.some((c) => c[0] === "/api/v1/health")).toBe(false);
  });

  it("在場人數區塊不設 live region", async () => {
    mock(null);
    renderHome();
    const sec = (await screen.findByRole("heading", { name: "現在人多嗎？" })).closest("section")!;
    expect(await within(sec).findByText("18／60")).toBeTruthy();
    expect(sec.querySelector("[aria-live],[role=status],[role=alert]")).toBeNull();
  });

  it("插圖都有渲染：主視覺與地圖帶 role=img 與中文 aria-label，其餘裝飾圖 aria-hidden", async () => {
    mock(null);
    const { container } = renderHome();
    await screen.findByRole("heading", { level: 1 });
    const imgs = screen.getAllByRole("img");
    expect(imgs).toHaveLength(2);
    for (const i of imgs) expect(i.getAttribute("aria-label")).toMatch(/[一-鿿]/);
    // 4 場館 + 3 步驟 = 7 張裝飾圖
    const decorative = container.querySelectorAll('svg[aria-hidden="true"]');
    expect(decorative.length).toBe(VENUES.length + 3);
    // 不含 <text>（圖中不放文字）、不含外部圖片
    expect(container.querySelector("svg text")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
  });
});

describe("在場人數失敗", () => {
  it("取不到資料時顯示「更新失敗」，不影響其餘區塊", async () => {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return res(401);
      return { data: undefined, error: undefined, response: { status: 500, ok: false } };
    }) as never);
    renderHome();
    expect(await screen.findByText("更新失敗")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "場館設施" })).toBeTruthy();
  });
});

describe("已登入者的首頁", () => {
  it("會員看不到宣傳區塊，但看得到在場人數；不出現後端狀態", async () => {
    mock(member);
    const { container } = renderHome();
    expect(await screen.findByRole("heading", { name: "現在人多嗎？" })).toBeTruthy();
    expect(await screen.findAllByText("18／60")).not.toHaveLength(0);
    for (const t of ["場館設施", "熱門課程", "免費註冊會員", "三步驟"]) expect(container.textContent).not.toContain(t);
    expect(screen.queryByRole("img")).toBeNull();
    for (const t of ["後端狀態", "資料庫"]) expect(container.textContent).not.toContain(t);
  });
});
