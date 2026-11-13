// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import StaffAccountsPage from "./StaffAccountsPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const admin: Me = { kind: "staff", id: 1, role: "sys_admin", permissions: ["manage_staff"] };
const row = (id: number, name: string, username: string, role: string, status = "active") => ({
  id, name, username, role, phone: "0912345678", status, created_at: "2026-11-13T10:00:00+08:00",
});
const rows = [row(1, "王管理", "admin1", "sys_admin"), row(2, "李櫃台", "fd01", "front_desk"), row(3, "陳停用", "old", "coach", "disabled")];
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });

let current: unknown[] = rows; // 清單端點目前回的資料；測試可在操作前改成「伺服器端的新狀態」
let listResponse: (() => unknown) | null = null; // 設定後，清單端點改回這個（例如 401）
const listCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/staff").length;
const loggedOut = () => vi.mocked(api.POST).mock.calls.some((c) => c[0] === "/api/v1/auth/logout");

function setup(list = rows, me: Me = admin) {
  current = list;
  listResponse = null;
  vi.mocked(api.GET).mockImplementation((async (path: string) =>
    path === "/api/v1/auth/me" ? res(200, me) : listResponse ? listResponse() : res(200, current)) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <StaffAccountsPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function chooseRole(label: string) {
  const trigger = screen.getByRole("combobox", { name: "角色" });
  fireEvent.keyDown(trigger, { key: "Enter" });
  fireEvent.click(await screen.findByRole("option", { name: label }));
}

describe("StaffAccountsPage", () => {
  beforeEach(() => {
    vi.mocked(api.POST).mockReset();
    vi.mocked(api.PATCH).mockReset();
  });
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("清單以中文顯示角色與狀態，停用者顯示「重新啟用」，頁面 title 與 h1 焦點", async () => {
    setup();
    const table = await screen.findByRole("table", { name: "員工列表" });
    expect(within(table).getByText("工作人員")).toBeTruthy();
    expect(within(table).getByText("系統管理員")).toBeTruthy();
    expect(within(table).getByText("教練")).toBeTruthy();
    expect(within(table).getByText("已停用")).toBeTruthy();
    expect(within(table).getAllByText("啟用中")).toHaveLength(2);
    expect(screen.getByRole("button", { name: "重新啟用：陳停用" })).toBeTruthy();
    expect(screen.queryByRole("button", { name: "停用：陳停用" })).toBeNull();
    expect(document.title).toBe("員工帳號｜運動中心");
    expect(document.activeElement).toBe(screen.getByRole("heading", { name: "員工帳號" }));
  });

  it("角色下拉列出四個中文角色", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "新增員工" }));
    const trigger = screen.getByRole("combobox", { name: "角色" });
    fireEvent.keyDown(trigger, { key: "Enter" });
    const options = (await screen.findAllByRole("option")).map((o) => o.textContent);
    expect(options).toEqual(["工作人員", "教練", "營運主管", "系統管理員"]);
  });

  it("新增成功：送出去空白的帳號與完整欄位，清單新增一列並顯示狀態訊息", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(res(201, row(9, "新人", "nw01", "coach")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "新增員工" }));
    fireEvent.change(screen.getByLabelText("姓名"), { target: { value: "新人" } });
    await chooseRole("教練");
    fireEvent.change(screen.getByLabelText("電話"), { target: { value: "0912345678" } });
    fireEvent.change(screen.getByLabelText("員工帳號"), { target: { value: " NW01 " } }); // 去空白並轉小寫
    current = [...rows, row(9, "新人", "nw01", "coach")]; // 伺服器端新增後的清單
    const before = listCalls();
    fireEvent.change(screen.getByLabelText("初始密碼"), { target: { value: "Abc12345" } });
    expect(screen.getByLabelText("初始密碼").getAttribute("autocomplete")).toBe("new-password");
    fireEvent.click(screen.getByRole("button", { name: "新增" }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("已新增：新人"));
    expect(vi.mocked(api.POST).mock.calls[0][1]).toEqual({
      body: { name: "新人", role: "coach", phone: "0912345678", username: "nw01", password: "Abc12345" },
    });
    expect(await screen.findByText("nw01")).toBeTruthy(); // 來自重新抓取的清單
    expect(listCalls()).toBeGreaterThan(before);
    expect(screen.queryByRole("form", { name: "新增員工" })).toBeNull();
  });

  it("前端驗證：空白、含空白帳號、弱密碼各自行內錯誤，焦點移到第一個錯誤欄，不呼叫 API", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "新增員工" }));
    fireEvent.change(screen.getByLabelText("員工帳號"), { target: { value: "a b" } });
    fireEvent.change(screen.getByLabelText("初始密碼"), { target: { value: "weak" } });
    fireEvent.click(screen.getByRole("button", { name: "新增" }));
    expect(await screen.findByText("請填寫姓名")).toBeTruthy();
    expect(screen.getByText("請選擇角色", { selector: "strong" })).toBeTruthy();
    expect(screen.getByText(/員工帳號格式不正確/)).toBeTruthy();
    expect(screen.getByText(/密碼須為 8/, { selector: "strong" })).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(screen.getByLabelText("姓名")));
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("USERNAME_TAKEN：錯誤顯示在帳號欄、焦點在帳號欄、已填內容保留", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(fail(409, "USERNAME_TAKEN") as never);
    fireEvent.click(await screen.findByRole("button", { name: "新增員工" }));
    fireEvent.change(screen.getByLabelText("姓名"), { target: { value: "新人" } });
    await chooseRole("工作人員");
    fireEvent.change(screen.getByLabelText("電話"), { target: { value: "0912345678" } });
    fireEvent.change(screen.getByLabelText("員工帳號"), { target: { value: "fd01" } });
    fireEvent.change(screen.getByLabelText("初始密碼"), { target: { value: "Abc12345" } });
    fireEvent.click(screen.getByRole("button", { name: "新增" }));
    expect(await screen.findByText("此員工帳號已存在")).toBeTruthy();
    expect(screen.getByText("請改用其他帳號。")).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(screen.getByLabelText("員工帳號")));
    expect((screen.getByLabelText("姓名") as HTMLInputElement).value).toBe("新人");
    expect((screen.getByLabelText("初始密碼") as HTMLInputElement).value).toBe("Abc12345");
  });

  it("編輯：帳號唯讀、不含密碼欄，只送出有變更的欄位", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, { ...rows[1], name: "李改名" }) as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：李櫃台" }));
    expect((screen.getByLabelText("員工帳號") as HTMLInputElement).readOnly).toBe(true);
    expect(screen.queryByLabelText("初始密碼")).toBeNull();
    fireEvent.change(screen.getByLabelText("姓名"), { target: { value: "李改名" } });
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("已更新：李改名"));
    const [path, init] = vi.mocked(api.PATCH).mock.calls[0] as unknown as [string, { params: unknown; body: unknown }];
    expect(path).toBe("/api/v1/staff/{staff_id}");
    expect(init).toEqual({ params: { path: { staff_id: 2 } }, body: { name: "李改名" } });
  });

  it("編輯角色遇 LAST_ADMIN：顯示在角色欄與建議行", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(422, "LAST_ADMIN") as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：王管理" }));
    await chooseRole("教練");
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    expect(await screen.findByText("至少需保留一位啟用中的系統管理員")).toBeTruthy();
    expect(screen.getByText("請先新增另一位系統管理員。")).toBeTruthy();
  });

  it("停用：AlertDialog 焦點落在「返回」；返回不呼叫 API 並把焦點還給該列的停用鈕", async () => {
    setup();
    const trigger = await screen.findByRole("button", { name: "停用：李櫃台" });
    fireEvent.click(trigger);
    const dialog = await screen.findByRole("alertdialog", { name: "停用員工" });
    expect(dialog.textContent).toContain("李櫃台");
    await waitFor(() => expect(document.activeElement).toBe(within(dialog).getByRole("button", { name: "返回" })));
    fireEvent.click(within(dialog).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(api.PATCH).not.toHaveBeenCalled();
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("button", { name: "停用：李櫃台" })));
  });

  it("停用失敗（LAST_ADMIN）：對話保持開啟、就地顯示錯誤、焦點在錯誤訊息，可再按返回", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(422, "LAST_ADMIN") as never);
    fireEvent.click(await screen.findByRole("button", { name: "停用：王管理" }));
    const dialog = await screen.findByRole("alertdialog", { name: "停用員工" });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認停用" }));
    const alert = await within(dialog).findByRole("alert");
    expect(alert.textContent).toContain("至少需保留一位啟用中的系統管理員");
    expect(alert.textContent).toContain("請先新增另一位系統管理員。");
    await waitFor(() => expect(document.activeElement).toBe(alert));
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    expect((within(dialog).getByRole("button", { name: "確認停用" }) as HTMLButtonElement).disabled).toBe(false);
    expect(vi.mocked(api.PATCH).mock.calls[0][1]).toEqual({ params: { path: { staff_id: 1 } }, body: { status: "disabled" } });
    expect(screen.getAllByText("啟用中")).toHaveLength(2); // 列沒有被改
    fireEvent.click(within(dialog).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  });

  it("停用成功：對話關閉、該列變「已停用」並顯示「重新啟用」，焦點回頁面標題、狀態訊息播報", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, { ...rows[1], status: "disabled" }) as never);
    fireEvent.click(await screen.findByRole("button", { name: "停用：李櫃台" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).queryByText(/這是你自己的帳號/)).toBeNull();
    current = [rows[0], { ...rows[1], status: "disabled" }, rows[2]]; // 伺服器端停用後的清單
    fireEvent.click(within(dialog).getByRole("button", { name: "確認停用" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(await screen.findByRole("button", { name: "重新啟用：李櫃台" })).toBeTruthy();
    expect(screen.getByRole("status").textContent).toBe("已停用：李櫃台");
    await waitFor(() => expect(document.activeElement).toBe(screen.getByRole("heading", { name: "員工帳號" })));
  });

  it("重新啟用：直接送出 status=active", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, { ...rows[2], status: "active" }) as never);
    fireEvent.click(await screen.findByRole("button", { name: "重新啟用：陳停用" }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("已重新啟用：陳停用"));
    expect(vi.mocked(api.PATCH).mock.calls[0][1]).toEqual({ params: { path: { staff_id: 3 } }, body: { status: "active" } });
  });

  it("重新啟用連點：請求進行中按鈕停用，只送出一次", async () => {
    setup();
    let finish!: (v: unknown) => void;
    vi.mocked(api.PATCH).mockReturnValue(new Promise((r) => (finish = r)) as never);
    const btn = await screen.findByRole("button", { name: "重新啟用：陳停用" });
    fireEvent.click(btn);
    fireEvent.click(btn);
    expect((btn as HTMLButtonElement).disabled).toBe(true);
    finish(res(200, { ...rows[2], status: "active" }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("已重新啟用：陳停用"));
    expect(api.PATCH).toHaveBeenCalledTimes(1);
  });

  it("重新啟用失敗：顯示錯誤、不顯示成功訊息，並重新抓清單", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(404, "NOT_FOUND") as never);
    await screen.findByRole("button", { name: "重新啟用：陳停用" });
    const before = listCalls();
    fireEvent.click(screen.getByRole("button", { name: "重新啟用：陳停用" }));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).not.toBe("");
    expect(screen.getByRole("status").textContent).toBe("");
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
  });

  it("編輯、停用、新增失敗後也重新抓清單", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(fail(409, "USERNAME_TAKEN") as never);
    vi.mocked(api.PATCH).mockResolvedValue(fail(422, "LAST_ADMIN") as never);
    await screen.findByRole("table", { name: "員工列表" });

    let before = listCalls(); // 編輯失敗
    fireEvent.click(screen.getByRole("button", { name: "編輯：王管理" }));
    await chooseRole("教練");
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    await screen.findByText("至少需保留一位啟用中的系統管理員");
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
    fireEvent.click(screen.getByRole("button", { name: "返回" }));

    before = listCalls(); // 停用失敗
    fireEvent.click(screen.getByRole("button", { name: "停用：王管理" }));
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "確認停用" }));
    await within(screen.getByRole("alertdialog")).findByRole("alert");
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
    fireEvent.click(within(screen.getByRole("alertdialog")).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());

    before = listCalls(); // 新增失敗
    fireEvent.click(screen.getByRole("button", { name: "新增員工" }));
    fireEvent.change(screen.getByLabelText("姓名"), { target: { value: "新人" } });
    await chooseRole("教練");
    fireEvent.change(screen.getByLabelText("電話"), { target: { value: "0912345678" } });
    fireEvent.change(screen.getByLabelText("員工帳號"), { target: { value: "fd01" } });
    fireEvent.change(screen.getByLabelText("初始密碼"), { target: { value: "Abc12345" } });
    fireEvent.click(screen.getByRole("button", { name: "新增" }));
    await screen.findByText("此員工帳號已存在");
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
  });

  it("工作階段失效（清單回 401）：呼叫登出，且不顯示錯誤訊息", async () => {
    setup();
    await screen.findByRole("table", { name: "員工列表" });
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    vi.mocked(api.PATCH).mockResolvedValue(fail(422, "LAST_ADMIN") as never);
    listResponse = () => fail(401, "UNAUTHENTICATED");
    fireEvent.click(screen.getByRole("button", { name: "編輯：王管理" }));
    await chooseRole("教練");
    fireEvent.click(screen.getByRole("button", { name: "儲存" })); // 失敗 → 重新抓清單 → 401
    await waitFor(() => expect(loggedOut()).toBe(true));
    expect(screen.queryAllByRole("alert").filter((a) => a.closest("form") === null)).toHaveLength(0);
  });

  it("停用自己：對話加警告；成功後直接登出、不顯示成功訊息", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, { ...rows[0], status: "disabled" }) as never);
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    fireEvent.click(await screen.findByRole("button", { name: "停用：王管理" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText(/這是你自己的帳號.*立即被登出/)).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "確認停用" }));
    await waitFor(() => expect(loggedOut()).toBe(true));
    expect(screen.getByRole("status").textContent).toBe("");
  });

  it("降級自己：角色欄顯示警告、成功後登出；降級他人不警告也不登出", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    vi.mocked(api.PATCH).mockResolvedValueOnce(res(200, { ...rows[1], role: "ops_manager" }) as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：李櫃台" }));
    await chooseRole("營運主管");
    expect(screen.queryByText(/你正在變更自己的角色/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toBe("已更新：李櫃台"));
    expect(loggedOut()).toBe(false);

    vi.mocked(api.PATCH).mockResolvedValueOnce(res(200, { ...rows[0], role: "coach" }) as never);
    fireEvent.click(screen.getByRole("button", { name: "編輯：王管理" }));
    expect(screen.queryByText(/你正在變更自己的角色/)).toBeNull(); // 還沒改角色
    await chooseRole("教練");
    expect(screen.getByText(/你正在變更自己的角色/)).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "儲存" }));
    await waitFor(() => expect(loggedOut()).toBe(true));
  });
});
