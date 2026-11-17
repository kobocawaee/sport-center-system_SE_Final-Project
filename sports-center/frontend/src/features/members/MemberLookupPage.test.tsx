// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import MemberLookupPage from "./MemberLookupPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const frontDesk: Me = { kind: "staff", id: 1, role: "front_desk", permissions: ["maintain_member", "register_member"] };
const onlyLookup: Me = { kind: "staff", id: 2, role: "front_desk", permissions: ["maintain_member"] };
const wang = {
  id: 7, member_no: "M000001", name: "王小明", birth_date: "1990-05-01", phone: "0912345678", email: "a@x.com", category: "general",
};
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });

let searchResponse: (q: string) => unknown = () => res(200, [wang]);
let ticketsResponse: () => unknown = () => res(200, []);
let suspensionResponse: () => unknown = () => res(200, { violation_points: 0, suspension_end_date: null });
const searchCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/members").map((c) => (c[1] as { params: { query: { q: string } } }).params.query.q);

function setup(me: Me = frontDesk) {
  searchResponse = () => res(200, [wang]);
  ticketsResponse = () => res(200, []);
  suspensionResponse = () => res(200, { violation_points: 0, suspension_end_date: null });
  vi.mocked(api.GET).mockImplementation((async (path: string, opts?: { params: { query: { q: string } } }) => {
    if (path === "/api/v1/auth/me") return res(200, me);
    if (path === "/api/v1/counter/members/{member_no}/tickets") return ticketsResponse();
    if (path === "/api/v1/members/{member_id}/suspension") return suspensionResponse();
    return searchResponse(opts!.params.query.q);
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <MemberLookupPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const logoutCalls = () => vi.mocked(api.POST).mock.calls.filter((c) => c[0] === "/api/v1/auth/logout").length;
const settle = () => new Promise<void>((r) => setTimeout(r, 30)); // 讓 setTimeout(0) 排隊的焦點動作跑完
// 記錄誰被呼叫 focus()：jsdom 裡 Radix 的焦點鎖會把焦點拉回對話框，光看 activeElement 抓不到「有人想把焦點搶去背景」
function spyFocus() {
  const targets: HTMLElement[] = [];
  const orig = HTMLElement.prototype.focus;
  const spy = vi.spyOn(HTMLElement.prototype, "focus").mockImplementation(function (this: HTMLElement, ...a) {
    targets.push(this);
    return orig.apply(this, a);
  });
  return { headingFocused: () => targets.some((t) => t.tagName === "H3"), restore: () => spy.mockRestore() };
}

async function lookup(q: string) {
  fireEvent.change(await screen.findByLabelText("查詢會員"), { target: { value: q } });
  fireEvent.click(screen.getByRole("button", { name: "查詢" }));
}

afterEach(() => {
  cleanup();
  vi.restoreAllMocks(); // 還原 spyFocus（測試中途失敗時也不殘留）
  vi.resetAllMocks();
});

describe("MemberLookupPage：查詢與卡片", () => {
  it("查詢列文案、頁面 title 與 h1 焦點、查詢結果標題", async () => {
    setup();
    const h1 = await screen.findByRole("heading", { name: "會員查詢", level: 1 });
    expect(document.title).toBe("會員查詢｜運動中心");
    expect(document.activeElement).toBe(h1);
    expect(screen.getByText("以會員編號、姓名或電話查詢")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "查詢結果", level: 2 }).className).toContain("sr-only");
  });

  it.each(["M000001", "王小", "0912345678"])("以「%s」查詢，卡片顯示基本資料與身分別", async (q) => {
    setup();
    await lookup(q);
    const card = await screen.findByRole("region", { name: "王小明" });
    expect(searchCalls()).toEqual([q]);
    expect(within(card).getByRole("heading", { name: "王小明", level: 3 }).getAttribute("tabindex")).toBe("-1");
    expect(within(card).getByRole("heading", { name: "基本資料", level: 4 })).toBeTruthy();
    for (const text of ["M000001", "1990/05/01", "0912345678", "a@x.com", "一般"]) expect(within(card).getAllByText(text).length).toBeGreaterThan(0);
    // 只有維護權限時只有編輯與重設密碼（售票、違規撤銷是連結，另有專屬測試）
    expect(within(card).getAllByRole("button").map((b) => b.textContent)).toEqual(["編輯", "重設密碼"]);
  });

  it("卡片「有效票券」區塊：每張一列（票種、剩餘次數、到期日、有效徽章），月票剩餘次數為「不限」", async () => {
    setup();
    ticketsResponse = () =>
      res(200, [
        { id: 1, ticket_name: "10 次計次卡", kind: "punch_card", venue_id: 1, venue_name: "健身房", total_uses: 10, remaining_uses: 5, start_date: "2026-10-20", end_date: "2027-01-17", effective_status: "active" },
        { id: 2, ticket_name: "30 天月票", kind: "monthly", venue_id: 1, venue_name: "健身房", total_uses: null, remaining_uses: null, start_date: "2026-11-01", end_date: "2026-11-30", effective_status: "active" },
      ]);
    await lookup("M000001");
    const card = await screen.findByRole("region", { name: "王小明" });
    expect(within(card).getByRole("heading", { name: "有效票券", level: 4 })).toBeTruthy();
    const rows = await within(card).findAllByRole("listitem");
    expect(rows.map((r) => r.textContent)).toEqual([
      "10 次計次卡剩餘次數 5 次到期日 2027/01/17有效",
      "30 天月票剩餘次數 不限到期日 2026/11/30有效",
    ]);
    const call = vi.mocked(api.GET).mock.calls.find((c) => c[0] === "/api/v1/counter/members/{member_no}/tickets") as unknown as [string, { params: { path: { member_no: string } } }];
    expect(call[1].params.path.member_no).toBe("M000001");
  });

  it("卡片無有效票券：顯示「沒有有效票券」；查詢失敗顯示錯誤但不影響基本資料", async () => {
    setup();
    await lookup("M000001");
    expect(await screen.findByText("沒有有效票券")).toBeTruthy();
    cleanup();
    setup();
    ticketsResponse = () => fail(500, "INTERNAL_ERROR");
    await lookup("M000001");
    const card = await screen.findByRole("region", { name: "王小明" });
    expect(await within(card).findByRole("alert")).toBeTruthy();
    expect(within(card).getAllByText("M000001").length).toBeGreaterThan(0);
  });

  it("空白查詢不送出並就地提示", async () => {
    setup();
    await lookup("   ");
    expect((await screen.findByText("請輸入會員編號、姓名或電話")).id).toBe("member-q-error");
    expect(searchCalls()).toEqual([]);
    expect(screen.getByLabelText("查詢會員").getAttribute("aria-invalid")).toBe("true");
  });

  it("查無資料與筆數上限提示", async () => {
    setup();
    searchResponse = () => res(200, []);
    await lookup("無此人");
    expect(await screen.findByText("查無資料")).toBeTruthy();
    searchResponse = () => res(200, Array.from({ length: 20 }, (_, i) => ({ ...wang, id: i + 1, name: `人${i}` })));
    await lookup("人");
    expect(await screen.findByText(/最多顯示 20 筆/)).toBeTruthy();
  });

  it("查詢失敗顯示 role=alert", async () => {
    setup();
    searchResponse = () => fail(403, "FORBIDDEN");
    await lookup("x");
    expect((await screen.findByRole("alert")).textContent).toBe("您沒有權限執行此操作");
  });

  it("查詢遇 UNAUTHENTICATED：登出（RequireAuth 導回登入頁）", async () => {
    setup();
    searchResponse = () => fail(401, "UNAUTHENTICATED");
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    await lookup("x");
    await waitFor(() => expect(logoutCalls()).toBe(1));
  });

  it("只有 maintain_member 時：沒有「代註冊」；卡片仍有編輯與重設密碼", async () => {
    setup(onlyLookup);
    await lookup("M000001");
    await screen.findByRole("region", { name: "王小明" });
    expect(screen.queryByRole("button", { name: "代註冊" })).toBeNull();
    expect(screen.getByRole("button", { name: "編輯" })).toBeTruthy();
  });
});

describe("MemberLookupPage：代註冊與初始密碼", () => {
  const created = { ...wang, id: 9, member_no: "M000009", name: "周美華", email: "new@x.com", initial_password: "Qx7mK2pLw9" };

  async function openRegister() {
    fireEvent.click(await screen.findByRole("button", { name: "代註冊" }));
    return screen.findByRole("dialog", { name: "代註冊" });
  }
  function fillRegister() {
    fireEvent.change(screen.getByLabelText("姓名"), { target: { value: "周美華" } });
    fireEvent.change(screen.getByLabelText("生日"), { target: { value: "1985-03-04" } });
    fireEvent.change(screen.getByLabelText("電話"), { target: { value: "0922333444" } });
    fireEvent.change(screen.getByLabelText("Email"), { target: { value: " New@X.com " } });
  }

  it("代註冊成功：不送密碼、Email 去空白轉小寫，先關閉表單再顯示初始密碼（只顯示一次）", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(res(201, created) as never);
    await openRegister();
    fillRegister();
    const focusSpy = spyFocus();
    fireEvent.click(screen.getByRole("button", { name: "註冊" }));

    const pw = await screen.findByRole("alertdialog", { name: "初始密碼（只顯示一次）" });
    expect(vi.mocked(api.POST).mock.calls[0][1]).toEqual({
      body: { name: "周美華", birth_date: "1985-03-04", phone: "0922333444", email: "new@x.com" },
    });
    expect(screen.queryByRole("dialog", { name: "代註冊" })).toBeNull(); // 不疊 Dialog
    expect(within(pw).getByText("Qx7mK2pLw9").tagName).not.toBe("INPUT"); // 一般可選取文字
    expect(within(pw).getByText("請交給會員，關閉後無法再查看。")).toBeTruthy();
    expect(document.activeElement).toBe(within(pw).getByRole("button", { name: "複製" }));
    // 先關閉的表單不可在稍後（setTimeout）把焦點搶去背景的卡片標題
    await settle();
    expect(document.activeElement).toBe(within(pw).getByRole("button", { name: "複製" }));
    expect(focusSpy.headingFocused()).toBe(false);
    focusSpy.restore();

    // Esc 與點外部都不關閉
    fireEvent.keyDown(pw, { key: "Escape" });
    fireEvent.pointerDown(document.body);
    fireEvent.click(document.body);
    expect(screen.getByRole("alertdialog", { name: "初始密碼（只顯示一次）" })).toBeTruthy();

    // 勾選前「完成」以 aria-disabled 停用，且不關閉
    const done = within(pw).getByRole("button", { name: "完成" });
    expect(done.getAttribute("aria-disabled")).toBe("true");
    expect(done.getAttribute("aria-describedby")).toBe("initial-password-hint");
    expect(within(pw).getByText("請先勾選確認")).toBeTruthy();
    fireEvent.click(done);
    expect(screen.getByRole("alertdialog", { name: "初始密碼（只顯示一次）" })).toBeTruthy();

    fireEvent.click(within(pw).getByRole("checkbox", { name: "我已將密碼交給會員" }));
    expect(done.getAttribute("aria-disabled")).toBe("false");
    fireEvent.click(done);
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(screen.queryByText("Qx7mK2pLw9")).toBeNull(); // 關閉後不再出現
    // 結果區顯示新會員卡片，焦點在卡片標題
    const card = screen.getByRole("region", { name: "周美華" });
    await waitFor(() => expect(document.activeElement).toBe(within(card).getByRole("heading", { level: 3 })));
    expect(JSON.stringify(vi.mocked(api.GET).mock.calls)).not.toContain("Qx7mK2pLw9");
  });

  it("「複製」成功以常駐 role=status 播報「已複製」", async () => {
    setup();
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    vi.mocked(api.POST).mockResolvedValue(res(201, created) as never);
    await openRegister();
    fillRegister();
    fireEvent.click(screen.getByRole("button", { name: "註冊" }));
    const pw = await screen.findByRole("alertdialog");
    const status = within(pw).getByRole("status");
    expect(status.textContent).toBe("");
    fireEvent.click(within(pw).getByRole("button", { name: "複製" }));
    await waitFor(() => expect(status.textContent).toBe("已複製"));
    expect(writeText).toHaveBeenCalledWith("Qx7mK2pLw9");
  });

  it("EMAIL_TAKEN：對話保持開啟、已填內容保留、焦點在 Email 欄並顯示建議行", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(fail(409, "EMAIL_TAKEN") as never);
    await openRegister();
    fillRegister();
    fireEvent.click(screen.getByRole("button", { name: "註冊" }));
    expect(await screen.findByText("此 Email 已被註冊")).toBeTruthy();
    expect(screen.getByText("請改用其他 Email。")).toBeTruthy();
    expect(screen.getByRole("dialog", { name: "代註冊" })).toBeTruthy();
    expect((screen.getByLabelText("姓名") as HTMLInputElement).value).toBe("周美華");
    const email = screen.getByLabelText("Email");
    expect(email.getAttribute("aria-invalid")).toBe("true");
    await waitFor(() => expect(document.activeElement).toBe(email));
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("代註冊遇 UNAUTHENTICATED（登入已過期）：登出，不顯示行內錯誤", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(fail(401, "UNAUTHENTICATED") as never);
    const dlg = await openRegister();
    fillRegister();
    fireEvent.click(screen.getByRole("button", { name: "註冊" }));
    await waitFor(() => expect(logoutCalls()).toBe(1));
    expect(within(dlg).queryByRole("alert")).toBeNull();
  });

  it("欄位未填：不送出，焦點移到第一個錯誤欄", async () => {
    setup();
    await openRegister();
    fireEvent.click(screen.getByRole("button", { name: "註冊" }));
    await waitFor(() => expect(document.activeElement).toBe(screen.getByLabelText("姓名")));
    expect(vi.mocked(api.POST)).not.toHaveBeenCalled();
  });
});

describe("MemberLookupPage：編輯與重設密碼", () => {
  async function openCard() {
    await lookup("M000001");
    return screen.findByRole("region", { name: "王小明" });
  }

  it("編輯只含姓名、生日、電話（沒有 Email 欄），只送有變更的欄位並更新卡片", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, { ...wang, name: "王大明", phone: "0999888777" }) as never);
    const card = await openCard();
    fireEvent.click(within(card).getByRole("button", { name: "編輯" }));
    const dlg = await screen.findByRole("dialog", { name: "編輯會員：王小明" });
    expect(within(dlg).queryByLabelText("Email")).toBeNull();
    fireEvent.change(within(dlg).getByLabelText("姓名"), { target: { value: "王大明" } });
    fireEvent.change(within(dlg).getByLabelText("電話"), { target: { value: "0999888777" } });
    fireEvent.click(within(dlg).getByRole("button", { name: "儲存" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect(vi.mocked(api.PATCH).mock.calls[0][1]).toMatchObject({ params: { path: { member_id: 7 } }, body: { name: "王大明", phone: "0999888777" } });
    expect(within(screen.getByRole("region", { name: "王大明" })).getByText("0999888777")).toBeTruthy();
    expect(screen.getByRole("status").textContent).toBe("已更新：王大明");
  });

  it("編輯失敗：對話保持開啟並就地顯示錯誤", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(404, "NOT_FOUND") as never);
    const card = await openCard();
    fireEvent.click(within(card).getByRole("button", { name: "編輯" }));
    const dlg = await screen.findByRole("dialog");
    fireEvent.change(within(dlg).getByLabelText("電話"), { target: { value: "0999888777" } });
    fireEvent.click(within(dlg).getByRole("button", { name: "儲存" }));
    expect((await within(dlg).findByRole("alert")).textContent).toBe("找不到指定的資料");
    expect(screen.getByRole("dialog")).toBeTruthy();
  });

  it("重設密碼：確認對話焦點在「返回」；確認後顯示新初始密碼（一次性）", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(res(200, { initial_password: "Nw5tR8vBq3" }) as never);
    const card = await openCard();
    fireEvent.click(within(card).getByRole("button", { name: "重設密碼" }));
    const confirm = await screen.findByRole("alertdialog", { name: "重設密碼" });
    expect(document.activeElement).toBe(within(confirm).getByRole("button", { name: "返回" }));
    const focusSpy = spyFocus();
    fireEvent.click(within(confirm).getByRole("button", { name: "確認重設" }));
    const pw = await screen.findByRole("alertdialog", { name: "初始密碼（只顯示一次）" });
    expect(within(pw).getByText("Nw5tR8vBq3")).toBeTruthy();
    await settle();
    expect(document.activeElement).toBe(within(pw).getByRole("button", { name: "複製" })); // 確認對話關閉不搶焦點
    expect(focusSpy.headingFocused()).toBe(false);
    focusSpy.restore();
    expect(vi.mocked(api.POST).mock.calls[0][0]).toBe("/api/v1/members/{member_id}/reset-password");
    fireEvent.click(within(pw).getByRole("checkbox"));
    fireEvent.click(within(pw).getByRole("button", { name: "完成" }));
    await waitFor(() => expect(screen.queryByText("Nw5tR8vBq3")).toBeNull());
    await waitFor(() => expect(document.activeElement).toBe(within(card).getByRole("heading", { level: 3 }))); // 完成後才回卡片標題
  });

  it("重設密碼遇 UNAUTHENTICATED：登出（RequireAuth 導回登入頁），不顯示行內錯誤", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(fail(401, "UNAUTHENTICATED") as never);
    const card = await openCard();
    fireEvent.click(within(card).getByRole("button", { name: "重設密碼" }));
    const confirm = await screen.findByRole("alertdialog", { name: "重設密碼" });
    fireEvent.click(within(confirm).getByRole("button", { name: "確認重設" }));
    await waitFor(() => expect(logoutCalls()).toBe(1));
    expect(within(confirm).queryByRole("alert")).toBeNull();
  });

  it("重設密碼失敗：確認對話保持開啟並顯示錯誤；返回不送出", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(fail(404, "NOT_FOUND") as never);
    const card = await openCard();
    fireEvent.click(within(card).getByRole("button", { name: "重設密碼" }));
    const confirm = await screen.findByRole("alertdialog", { name: "重設密碼" });
    fireEvent.click(within(confirm).getByRole("button", { name: "確認重設" }));
    expect((await within(confirm).findByRole("alert")).textContent).toBe("找不到指定的資料");
    expect(screen.getByRole("alertdialog", { name: "重設密碼" })).toBeTruthy();
    fireEvent.click(within(confirm).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  });
});

describe("MemberLookupPage：售票按鈕（Story 5.4）", () => {
  const seller: Me = { kind: "staff", id: 3, role: "front_desk", permissions: ["maintain_member", "sell_ticket"] };

  it("具 sell_ticket：卡片有「售票」連結，帶會員編號到 /s/tickets", async () => {
    setup(seller);
    await lookup("M000001");
    const link = await screen.findByRole("link", { name: "售票：王小明" });
    expect(link.getAttribute("href")).toBe("/s/tickets?member_no=M000001");
  });

  it("沒有 sell_ticket：不顯示「售票」", async () => {
    setup(onlyLookup);
    await lookup("M000001");
    await screen.findByRole("heading", { name: "王小明", level: 3 });
    expect(screen.queryByRole("link", { name: /售票/ })).toBeNull();
  });
});

describe("MemberLookupPage：違規撤銷連結（Story 7.3）", () => {
  const revoker: Me = { kind: "staff", id: 3, role: "front_desk", permissions: ["maintain_member", "revoke_violation"] };

  it("具 revoke_violation：卡片有「違規撤銷」連結，帶會員編號到 /s/violations", async () => {
    setup(revoker);
    await lookup("M000001");
    const link = await screen.findByRole("link", { name: "違規撤銷：王小明" });
    expect(link.getAttribute("href")).toBe("/s/violations?member_no=M000001");
  });

  it("Story 7.4：停權中顯示點數、「停權中」徽章與完整年份的結束日；用會員內部 id 查詢", async () => {
    setup(revoker);
    suspensionResponse = () => res(200, { violation_points: 1, suspension_end_date: "2026-12-16" });
    await lookup("M000001");
    const box = await screen.findByTestId("suspension-summary");
    expect(box.textContent).toContain("違規點數 1 點");
    expect(within(box).getByText("停權中")).toBeTruthy();
    expect(box.textContent).toContain("停權至 2026/12/16");
    expect(vi.mocked(api.GET)).toHaveBeenCalledWith("/api/v1/members/{member_id}/suspension", { params: { path: { member_id: 7 } } });
  });

  it("Story 7.4：沒有停權只顯示點數，不出現任何停權字樣", async () => {
    setup(revoker);
    suspensionResponse = () => res(200, { violation_points: 2, suspension_end_date: null });
    await lookup("M000001");
    const box = await screen.findByTestId("suspension-summary");
    expect(box.textContent).toContain("違規點數 2 點");
    expect(box.textContent).not.toContain("停權");
  });

  it("Story 7.4：沒有 revoke_violation 不查詢、不顯示摘要（避免打到 403）", async () => {
    setup(onlyLookup);
    await lookup("M000001");
    await screen.findByRole("heading", { name: "王小明", level: 3 });
    await settle();
    expect(screen.queryByTestId("suspension-summary")).toBeNull();
    expect(vi.mocked(api.GET).mock.calls.some((c) => c[0] === "/api/v1/members/{member_id}/suspension")).toBe(false);
  });

  it("Story 7.4：摘要載入失敗，卡片其他內容照常顯示", async () => {
    setup(revoker);
    suspensionResponse = () => fail(500, "INTERNAL_ERROR");
    await lookup("M000001");
    expect(await screen.findByText("無法載入違規點數與停權狀態")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "王小明", level: 3 })).toBeTruthy();
    expect(screen.getByText("基本資料")).toBeTruthy();
    expect(screen.getByRole("link", { name: "違規撤銷：王小明" })).toBeTruthy();
  });

  it("沒有 revoke_violation：不顯示「違規撤銷」", async () => {
    setup(onlyLookup);
    await lookup("M000001");
    await screen.findByRole("heading", { name: "王小明", level: 3 });
    expect(screen.queryByRole("link", { name: /違規撤銷/ })).toBeNull();
  });
});
