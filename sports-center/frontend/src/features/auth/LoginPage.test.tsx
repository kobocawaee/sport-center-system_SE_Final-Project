// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "./AuthProvider";
import LoginPage from "./LoginPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });

function mockGet(devTools: boolean) {
  vi.mocked(api.GET).mockImplementation(((path: string) =>
    Promise.resolve(path === "/api/dev/clock" ? (devTools ? res(200, { now: "x" }) : res(404)) : res(401))) as never);
}

function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={["/login"]}>
        <AuthProvider>
          <LoginPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("LoginPage", () => {
  beforeEach(() => {
    mockGet(false);
    vi.mocked(api.POST).mockReset();
  });
  afterEach(cleanup);

  it("有會員／員工兩個分頁籤，預設會員；欄位帶 autocomplete", () => {
    setup();
    const tabs = screen.getAllByRole("tab");
    expect(tabs.map((t) => t.textContent)).toEqual(["會員（以 Email）", "員工（以員工帳號）"]);
    expect(tabs[0].getAttribute("aria-selected")).toBe("true");
    expect(screen.getByLabelText("Email").getAttribute("autocomplete")).toBe("username");
    expect(screen.getByLabelText("密碼").getAttribute("autocomplete")).toBe("current-password");
  });

  it("會員分頁呼叫會員登入端點（Email 欄），員工分頁呼叫員工端點", async () => {
    vi.mocked(api.POST).mockResolvedValue(res(200, { kind: "member", id: 1, role: null, permissions: [] }) as never);
    setup();
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "a@x.com" } });
    fireEvent.change(screen.getByLabelText("密碼"), { target: { value: "Abc12345" } });
    fireEvent.click(screen.getByRole("button", { name: "登入" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledTimes(1));
    expect(vi.mocked(api.POST).mock.calls[0]).toEqual([
      "/api/v1/auth/member/login",
      { body: { email: "a@x.com", password: "Abc12345" } },
    ]);
  });

  it("切到員工分頁後以員工帳號登入；方向鍵可切換分頁", async () => {
    vi.mocked(api.POST).mockResolvedValue(res(200, { kind: "staff", id: 2, role: "front_desk", permissions: [] }) as never);
    setup();
    fireEvent.keyDown(screen.getByRole("tab", { name: "會員（以 Email）" }), { key: "ArrowRight" });
    expect(screen.getByRole("tab", { name: "員工（以員工帳號）" }).getAttribute("aria-selected")).toBe("true");
    fireEvent.change(screen.getByLabelText("員工帳號"), { target: { value: "fd" } });
    fireEvent.change(screen.getByLabelText("密碼"), { target: { value: "Abc12345" } });
    fireEvent.click(screen.getByRole("button", { name: "登入" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalled());
    expect(vi.mocked(api.POST).mock.calls[0]).toEqual([
      "/api/v1/auth/staff/login",
      { body: { username: "fd", password: "Abc12345" } },
    ]);
  });

  it.each([
    ["INVALID_CREDENTIALS", 401, {}, "帳號或密碼錯誤"],
    ["ACCOUNT_DISABLED", 403, {}, "此帳號已停用"],
    ["TOO_MANY_ATTEMPTS", 429, { retry_after_minutes: 9 }, "嘗試次數過多，請 9 分鐘後再試"],
  ])("%s：顯示訊息、不清掉帳號", async (code, status, details, text) => {
    vi.mocked(api.POST).mockResolvedValue(fail(status, code, details) as never);
    setup();
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "a@x.com" } });
    fireEvent.change(screen.getByLabelText("密碼"), { target: { value: "Abc12345" } });
    fireEvent.click(screen.getByRole("button", { name: "登入" }));
    expect((await screen.findByRole("alert")).textContent).toBe(text);
    expect((screen.getByLabelText("Email") as HTMLInputElement).value).toBe("a@x.com");
    expect(screen.getByLabelText("Email").getAttribute("aria-invalid")).toBe("true");
    // 例外於「不清空已填內容」：密碼欄清空，焦點移到密碼欄
    expect((screen.getByLabelText("密碼") as HTMLInputElement).value).toBe("");
    await waitFor(() => expect(document.activeElement).toBe(screen.getByLabelText("密碼")));
  });

  it("dev tools 探測回 502：不顯示示範帳號", async () => {
    vi.mocked(api.GET).mockImplementation(((path: string) =>
      Promise.resolve(path === "/api/dev/clock" ? res(502) : res(401))) as never);
    setup();
    await waitFor(() => expect(api.GET).toHaveBeenCalledWith("/api/dev/clock"));
    expect(screen.queryByText("示範帳號")).toBeNull();
  });

  it("dev tools 未啟用：不顯示示範帳號", async () => {
    setup();
    await waitFor(() => expect(api.GET).toHaveBeenCalledWith("/api/dev/clock"));
    expect(screen.queryByText("示範帳號")).toBeNull();
  });

  it("dev tools 啟用：點示範帳號只帶入帳號、不帶密碼，並切到對應分頁", async () => {
    mockGet(true);
    setup();
    fireEvent.click(await screen.findByText("示範帳號"));
    fireEvent.click(screen.getByRole("button", { name: /demo_admin/ }));
    expect((screen.getByLabelText("員工帳號") as HTMLInputElement).value).toBe("demo_admin");
    expect((screen.getByLabelText("密碼") as HTMLInputElement).value).toBe("");
  });

  it("示範帳號清單用角色字典：front_desk 顯示「工作人員」而非「櫃台」", async () => {
    mockGet(true);
    setup();
    fireEvent.click(await screen.findByText("示範帳號"));
    expect(screen.getByRole("button", { name: "工作人員：demo_front_desk" })).toBeTruthy();
    expect(screen.queryByText(/櫃台/)).toBeNull();
  });

  // 與 backend/tests/integration/test_cli.py 的 LOGIN_PAGE_* 同一份清單：兩邊各自對照 seed-demo，任一邊改了就會失敗
  const EXPECTED = {
    員工: ["demo_front_desk", "demo_coach", "demo_coach_wang", "demo_coach_chen", "demo_coach_lin", "demo_ops", "demo_admin"],
    會員: ["demo.member@example.com", "demo.senior@example.com"],
  };

  it("示範帳號依「員工」「會員」分組，各有標題與清單，帳號與 seed-demo 一致", async () => {
    mockGet(true);
    setup();
    fireEvent.click(await screen.findByText("示範帳號"));
    for (const [title, accounts] of Object.entries(EXPECTED)) {
      const group = screen.getByRole("heading", { name: title }).closest("section")!;
      const items = within(group).getAllByRole("listitem");
      expect(items.map((li) => li.textContent!.split("：")[1])).toEqual(accounts);
      for (const btn of within(group).getAllByRole("button")) expect(btn.className).toContain("min-h-11"); // 觸控高度 ≥ 44px
    }
    expect(screen.getAllByRole("button", { name: /：demo/ })).toHaveLength(9);
  });

  it("新教練與長者會員可點選帶入：只帶帳號、不帶密碼，並切到對應分頁", async () => {
    mockGet(true);
    setup();
    fireEvent.click(await screen.findByText("示範帳號"));
    fireEvent.click(screen.getByRole("button", { name: "教練（林教練）：demo_coach_lin" }));
    expect((screen.getByLabelText("員工帳號") as HTMLInputElement).value).toBe("demo_coach_lin");
    fireEvent.click(screen.getByRole("button", { name: "長者會員（身分別折扣）：demo.senior@example.com" }));
    expect((screen.getByLabelText("Email") as HTMLInputElement).value).toBe("demo.senior@example.com");
    expect(screen.getByRole("tab", { name: "會員（以 Email）" }).getAttribute("aria-selected")).toBe("true");
    expect((screen.getByLabelText("密碼") as HTMLInputElement).value).toBe("");
  });
});
