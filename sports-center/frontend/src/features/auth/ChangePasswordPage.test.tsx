// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import ChangePasswordPage from "./ChangePasswordPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));
const logout = vi.fn().mockResolvedValue(undefined);
vi.mock("./AuthProvider", () => ({ useAuth: () => ({ logout }) }));

const res = (status: number, error?: unknown) => ({ data: undefined, error, response: { status } });
const fail = (status: number, code: string) => res(status, { error: { code, message: "x", details: {} } });

function fill(oldPw: string, newPw: string) {
  fireEvent.change(screen.getByLabelText("目前的密碼"), { target: { value: oldPw } });
  fireEvent.change(screen.getByLabelText("新密碼"), { target: { value: newPw } });
  fireEvent.click(screen.getByRole("button", { name: "更新密碼" }));
}

describe("ChangePasswordPage", () => {
  beforeEach(() => {
    vi.mocked(api.POST).mockReset();
    logout.mockClear();
    render(
      <MemoryRouter>
        <ChangePasswordPage />
      </MemoryRouter>,
    );
  });
  afterEach(cleanup);

  it("新密碼不合規：本地擋下、不送出，焦點在新密碼欄", async () => {
    fill("Abc12345", "12345678");
    expect(await screen.findByText(/密碼須為 8～128 碼/, { selector: "strong" })).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();
    await waitFor(() => expect(document.activeElement).toBe(screen.getByLabelText("新密碼")));
  });

  it("成功：送出兩個密碼、顯示已更新並清空欄位", async () => {
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    fill("Abc12345", "Newpass99");
    expect(await screen.findByRole("status")).toBeTruthy();
    expect(vi.mocked(api.POST).mock.calls[0]).toEqual([
      "/api/v1/auth/change-password",
      { body: { old_password: "Abc12345", new_password: "Newpass99" } },
    ]);
    expect((screen.getByLabelText("目前的密碼") as HTMLInputElement).value).toBe("");
  });

  it("WRONG_OLD_PASSWORD：標在目前密碼欄", async () => {
    vi.mocked(api.POST).mockResolvedValue(fail(422, "WRONG_OLD_PASSWORD") as never);
    fill("Wrong1234", "Newpass99");
    expect(await screen.findByText("目前的密碼不正確")).toBeTruthy();
    expect(screen.getByLabelText("目前的密碼").getAttribute("aria-invalid")).toBe("true");
  });

  it("UNAUTHENTICATED：登出（清身分，交由 RequireAuth 導回 /login），不顯示行內錯誤", async () => {
    vi.mocked(api.POST).mockResolvedValue(fail(401, "UNAUTHENTICATED") as never);
    fill("Abc12345", "Newpass99");
    await waitFor(() => expect(logout).toHaveBeenCalledTimes(1));
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
