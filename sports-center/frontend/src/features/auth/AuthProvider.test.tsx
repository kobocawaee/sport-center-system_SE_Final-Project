// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider, useAuth } from "./AuthProvider";
import type { Me } from "./permissions";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const staff: Me = { kind: "staff", id: 1, role: "sys_admin", permissions: ["manage_venue"] };
const res = (status: number, data?: unknown) => ({ data, error: undefined, response: { status } });

function Probe() {
  const { me, loading, login, logout } = useAuth();
  if (loading) return <p>載入中</p>;
  return (
    <div>
      <p>{me ? `已登入:${me.role}` : "未登入"}</p>
      <button onClick={() => login("staff", "admin", "Abc12345")}>登入</button>
      <button onClick={() => logout().catch(() => {})}>登出</button>
    </div>
  );
}

function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <AuthProvider>
        <Probe />
      </AuthProvider>
    </QueryClientProvider>,
  );
  return qc;
}

describe("AuthProvider", () => {
  beforeEach(() => {
    vi.mocked(api.GET).mockResolvedValue(res(401) as never); // 起始為未登入
  });
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("登入成功後畫面立即更新為已登入，登出後立即回到未登入（不需重新整理）", async () => {
    vi.mocked(api.POST).mockImplementation((async (path: string) =>
      path === "/api/v1/auth/logout" ? res(204) : res(200, staff)) as never);
    setup();

    await screen.findByText("未登入");
    screen.getByText("登入").click();
    await screen.findByText("已登入:sys_admin");

    screen.getByText("登出").click();
    await screen.findByText("未登入");
  });

  it("登入與登出時清掉其他使用者的快取，但保留身分 query", async () => {
    vi.mocked(api.POST).mockImplementation((async (path: string) =>
      path === "/api/v1/auth/logout" ? res(204) : res(200, staff)) as never);
    const qc = setup();
    await screen.findByText("未登入");
    qc.setQueryData(["payments", "mine"], [1, 2, 3]);

    screen.getByText("登入").click();
    await screen.findByText("已登入:sys_admin");
    expect(qc.getQueryData(["payments", "mine"])).toBeUndefined();
    expect(qc.getQueryData(["auth", "me"])).toEqual(staff);

    qc.setQueryData(["payments", "mine"], [4]);
    screen.getByText("登出").click();
    await waitFor(() => expect(qc.getQueryData(["auth", "me"])).toBeNull());
    expect(qc.getQueryData(["payments", "mine"])).toBeUndefined();
  });

  it("登出 API 失敗時仍清掉本機登入狀態", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, staff) as never);
    vi.mocked(api.POST).mockRejectedValue(new Error("network"));
    setup();
    await screen.findByText("已登入:sys_admin");

    screen.getByText("登出").click();
    await screen.findByText("未登入");
  });
});
