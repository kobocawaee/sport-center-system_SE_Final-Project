// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import ProfilePage from "./ProfilePage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const member: Me = { kind: "member", id: 1, role: null, permissions: ["edit_profile"] };
const profile = {
  id: 1, member_no: "M000388", name: "劉阿杰", birth_date: "1990-05-01",
  phone: "0912345678", email: "a@x.com", category: "general",
};
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) =>
  res(status, undefined, { error: { code, message: "x", details } });

const noSuspension = { violation_points: 0, suspension_end_date: null };

function mockGet(me: Me | null, profileRes: unknown = res(200, profile), summaryRes: unknown = res(200, noSuspension)) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return me ? res(200, me) : res(401);
    if (path === "/api/v1/violations/summary") return summaryRes;
    return profileRes;
  }) as never);
}

function setup(ui: React.ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>{ui}</AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return qc;
}


describe("ProfilePage", () => {
  beforeEach(() => vi.mocked(api.PATCH).mockReset());
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("顯示 QR（置頂）、會員編號、姓名、身分別；姓名生日唯讀", async () => {
    mockGet(member);
    setup(<ProfilePage />);
    expect(await screen.findByText("M000388")).toBeTruthy();
    expect(screen.getByRole("img", { name: "會員 QR 碼" })).toBeTruthy();
    expect(screen.getByText("一般")).toBeTruthy();
    expect(screen.queryByLabelText("姓名")).toBeNull();
    expect(screen.queryByText(/停權/)).toBeNull(); // 沒有停權：不出現停權相關字樣
  });

  it("Story 7.4：常駐顯示違規點數；沒有停權時沒有「停權中」徽章與「停權至」", async () => {
    mockGet(member, res(200, profile), res(200, { violation_points: 2, suspension_end_date: null }));
    setup(<ProfilePage />);
    const box = await screen.findByTestId("suspension-summary");
    expect(box.textContent).toContain("違規點數 2 點");
    expect(screen.queryByText("停權中")).toBeNull();
    expect(screen.queryByText(/停權至/)).toBeNull();
  });

  it("Story 7.4：停權中顯示紅色（danger）「停權中」徽章與完整年份的「停權至 2026/12/16」", async () => {
    mockGet(member, res(200, profile), res(200, { violation_points: 1, suspension_end_date: "2026-12-16" }));
    setup(<ProfilePage />);
    const badge = await screen.findByText("停權中");
    expect(badge.className).toContain("bg-danger-tint");
    expect(screen.getByText("停權至 2026/12/16")).toBeTruthy();
    expect(screen.getByTestId("suspension-summary").textContent).toContain("違規點數 1 點");
    expect(vi.mocked(api.GET)).toHaveBeenCalledWith("/api/v1/violations/summary");
  });

  it("Story 7.4：摘要載入失敗，個人頁其他內容照常", async () => {
    mockGet(member, res(200, profile), fail(500, "INTERNAL_ERROR"));
    setup(<ProfilePage />);
    expect(await screen.findByText("M000388")).toBeTruthy();
    expect(screen.getByLabelText("電話")).toBeTruthy();
    expect(screen.queryByTestId("suspension-summary")).toBeNull();
  });

  it("儲存成功：送出去空白的電話與 Email、顯示已更新", async () => {
    mockGet(member);
    vi.mocked(api.PATCH).mockResolvedValue(res(200, { ...profile, phone: "0922222222", email: "n@x.com" }) as never);
    setup(<ProfilePage />);
    await screen.findByText("M000388");
    fireEvent.change(screen.getByLabelText("電話"), { target: { value: " 0922222222 " } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "N@x.com" } });
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    expect(await screen.findByRole("status")).toBeTruthy();
    expect(vi.mocked(api.PATCH).mock.calls[0]).toEqual([
      "/api/v1/members/me",
      { body: { phone: "0922222222", email: "N@x.com" } },
    ]);
    expect((screen.getByLabelText("Email") as HTMLInputElement).value).toBe("n@x.com");
  });

  it("格式錯誤：本地擋下、不送出，焦點在第一個錯誤欄", async () => {
    mockGet(member);
    setup(<ProfilePage />);
    await screen.findByText("M000388");
    fireEvent.change(screen.getByLabelText("電話"), { target: { value: "abc" } });
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    expect(await screen.findByText(/電話格式不正確/)).toBeTruthy();
    expect(api.PATCH).not.toHaveBeenCalled();
    await waitFor(() => expect(document.activeElement).toBe(screen.getByLabelText("電話")));
  });

  it("EMAIL_TAKEN：標在 Email 欄，已填內容保留", async () => {
    mockGet(member);
    vi.mocked(api.PATCH).mockResolvedValue(fail(409, "EMAIL_TAKEN") as never);
    setup(<ProfilePage />);
    await screen.findByText("M000388");
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: "b@x.com" } });
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    expect(await screen.findByText(/此 Email 已被註冊/)).toBeTruthy();
    expect(screen.getByLabelText("Email").getAttribute("aria-invalid")).toBe("true");
    expect((screen.getByLabelText("Email") as HTMLInputElement).value).toBe("b@x.com");
  });

  it("其他錯誤碼：顯示該碼的中文訊息", async () => {
    mockGet(member);
    vi.mocked(api.PATCH).mockResolvedValue(fail(422, "FIELD_NOT_EDITABLE") as never);
    setup(<ProfilePage />);
    await screen.findByText("M000388");
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    expect(await screen.findByRole("alert")).toBeTruthy();
    expect(screen.getByText("姓名與生日不可自行修改，請洽櫃檯")).toBeTruthy();
  });
});

describe("ProfilePage：工作階段失效與儲存狀態", () => {
  beforeEach(() => vi.mocked(api.PATCH).mockReset());
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("GET /members/me 回 UNAUTHENTICATED：呼叫登出，不顯示行內錯誤", async () => {
    mockGet(member, fail(401, "UNAUTHENTICATED"));
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    setup(<ProfilePage />);
    await waitFor(() => expect(vi.mocked(api.POST).mock.calls.map((c) => c[0])).toContain("/api/v1/auth/logout"));
    expect(screen.queryByRole("alert")).toBeNull();
  });

  it("儲存成功後再改欄位，「資料已更新」即消失", async () => {
    mockGet(member);
    vi.mocked(api.PATCH).mockResolvedValue(res(200, { ...profile, phone: "0922222222" }) as never);
    setup(<ProfilePage />);
    await screen.findByText("M000388");
    fireEvent.change(screen.getByLabelText("電話"), { target: { value: "0922222222" } });
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    expect(await screen.findByRole("status")).toBeTruthy();
    fireEvent.change(screen.getByLabelText("電話"), { target: { value: "0933333333" } });
    expect(screen.queryByRole("status")).toBeNull();
  });
});
