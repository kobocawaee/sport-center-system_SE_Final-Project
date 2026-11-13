// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import RegisterPage from "./RegisterPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });

function setup() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={["/register"]}>
        <AuthProvider>
          <RegisterPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function fill(over: Partial<Record<string, string>> = {}) {
  const v = { 姓名: "王小明", 生日: "1990-05-01", 電話: "0912345678", Email: "A@x.com", 密碼: "Abc12345", ...over };
  for (const [label, value] of Object.entries(v)) {
    fireEvent.change(screen.getByLabelText(label), { target: { value } });
  }
}

describe("RegisterPage", () => {
  beforeEach(() => {
    vi.mocked(api.GET).mockResolvedValue(res(401) as never); // /auth/me：未登入
    vi.mocked(api.POST).mockReset();
  });
  afterEach(cleanup);

  it("缺欄位：欄位旁顯示錯誤、aria-invalid、焦點在第一個錯誤欄，不送出", async () => {
    setup();
    fill({ 姓名: "" });
    fireEvent.click(screen.getByRole("button", { name: "註冊" }));
    const name = await screen.findByLabelText("姓名");
    expect(name.getAttribute("aria-invalid")).toBe("true");
    expect(screen.getByText("請填寫姓名")).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(name));
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("EMAIL_TAKEN：Email 欄顯示錯誤與建議行，已填內容保留", async () => {
    vi.mocked(api.POST).mockResolvedValueOnce(fail(409, "EMAIL_TAKEN") as never);
    setup();
    fill();
    fireEvent.click(screen.getByRole("button", { name: "註冊" }));
    expect(await screen.findByText("此 Email 已被註冊")).toBeTruthy();
    expect(screen.getByText(/請改用其他 Email/)).toBeTruthy();
    const email = screen.getByLabelText("Email") as HTMLInputElement;
    expect(email.getAttribute("aria-invalid")).toBe("true");
    expect(email.value).toBe("A@x.com");
    expect((screen.getByLabelText("姓名") as HTMLInputElement).value).toBe("王小明");
  });

  it("WEAK_PASSWORD（伺服器端）標在密碼欄", async () => {
    vi.mocked(api.POST).mockResolvedValueOnce(fail(422, "WEAK_PASSWORD") as never);
    setup();
    fill();
    fireEvent.click(screen.getByRole("button", { name: "註冊" }));
    await waitFor(() => expect(screen.getByLabelText("密碼").getAttribute("aria-invalid")).toBe("true"));
  });

  it("成功：以小寫 Email 送出註冊，接著用同一組帳密登入", async () => {
    vi.mocked(api.POST)
      .mockResolvedValueOnce(res(201, { id: 1, member_no: "M000001" }) as never)
      .mockResolvedValueOnce(res(200, { kind: "member", id: 1, role: null, permissions: [] }) as never);
    setup();
    fill();
    fireEvent.click(screen.getByRole("button", { name: "註冊" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledTimes(2));
    const calls = vi.mocked(api.POST).mock.calls as unknown as [string, { body: Record<string, string> }][];
    expect(calls[0][0]).toBe("/api/v1/members");
    expect(calls[0][1].body.email).toBe("a@x.com");
    expect(calls[1][0]).toBe("/api/v1/auth/member/login");
    expect(calls[1][1].body).toEqual({ email: "a@x.com", password: "Abc12345" });
  });
});
