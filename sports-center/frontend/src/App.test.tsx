// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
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

function renderAt(path: string) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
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

describe("會員頁首（走真實路由）", () => {
  it.each(["/", "/m/profile", "/change-password"])("會員在 %s 都有頁首（名稱、連結、登出）", async (path) => {
    mockApi(member);
    renderAt(path);
    expect(await screen.findByText("劉阿杰（M000388）")).toBeTruthy();
    const nav = screen.getByRole("navigation", { name: "會員功能" });
    const hrefs = Array.from(nav.querySelectorAll("a")).map((a) => a.getAttribute("href"));
    expect(hrefs).toEqual(["/m/profile", "/change-password"]);
    expect(screen.getByRole("button", { name: "登出" })).toBeTruthy();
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

  it("/login 與 /register 不帶頁首", async () => {
    mockApi(member);
    renderAt("/login");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByRole("navigation", { name: "會員功能" })).toBeNull();
    cleanup();
    renderAt("/register");
    await screen.findByRole("heading", { level: 1 });
    expect(screen.queryByRole("navigation", { name: "會員功能" })).toBeNull();
  });
});

describe("非會員的帳號列", () => {
  it("員工維持原本顯示，且不呼叫 /members/me", async () => {
    mockApi(staff);
    renderAt("/change-password");
    expect(await screen.findByText(/員工（front_desk）/)).toBeTruthy();
    expect(screen.queryByRole("navigation", { name: "會員功能" })).toBeNull();
    expect(profileCalls()).toBe(0);
  });

  it("訪客在首頁只有註冊與登入，且不呼叫 /members/me", async () => {
    mockApi(null);
    renderAt("/");
    expect(await screen.findByRole("link", { name: "登入" })).toBeTruthy();
    expect(screen.getByRole("link", { name: "註冊" })).toBeTruthy();
    expect(profileCalls()).toBe(0);
  });
});
