// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import MyViolationsTab from "./MyViolationsTab";
import StaffViolationsPage from "./StaffViolationsPage";
import { MY_VIOLATIONS_KEY, memberSuspensionKey } from "./violationsApi";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const err = (status: number, code: string) => res(status, undefined, { error: { code, message: "x", details: {} } });
const vio = (id: number, over: object = {}) => ({
  id, source_type: "reservation", source_id: id, reason: "no_show", occurred_at: "2026-11-10T19:15:00+08:00",
  revoked: false, revoke_reason: null, revoked_at: null, revoked_by_name: null, ...over,
});
const staffMe = { kind: "staff", id: 2, role: "front_desk", permissions: ["revoke_violation", "maintain_member"] };
const memberMe = { kind: "member", id: 1, role: null, permissions: ["reserve"] };

const brief = { id: 7, member_no: "M000001", name: "王小明" };
type H = { list?: () => unknown; revoke?: () => unknown; me?: unknown; suspension?: () => unknown };
function mock(h: H) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, h.me ?? staffMe);
    if (path === "/api/v1/violations") return h.list?.() ?? res(200, { member: brief, items: [] });
    if (path === "/api/v1/members/{member_id}/suspension") return h.suspension?.() ?? res(200, { violation_points: 0, suspension_end_date: null });
    return res(404);
  }) as never);
  vi.mocked(api.POST).mockImplementation((async () => h.revoke?.() ?? res(200, vio(1, { revoked: true, revoke_reason: "申訴成立", revoked_by_name: "fd" }))) as never);
}
function setupStaff(url = "/s/violations?member_no=M000001") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>
        <AuthProvider>
          <Routes>
            <Route path="/s/violations" element={<StaffViolationsPage />} />
            <Route path="/s/members" element={<p>會員查詢頁</p>} />
          </Routes>
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return qc;
}
const listCalls = () => vi.mocked(api.GET).mock.calls.filter((c) => c[0] === "/api/v1/violations").length;

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("會員「我的紀錄」違規分頁", () => {
  function setupTab() {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(<QueryClientProvider client={qc}><MemoryRouter><AuthProvider><MyViolationsTab /></AuthProvider></MemoryRouter></QueryClientProvider>);
    return qc;
  }

  it("列出違規與狀態徽章：有效、已撤銷（附撤銷原因）；不傳 member 參數", async () => {
    mock({ me: memberMe, list: () => res(200, { items: [vio(2), vio(1, { revoked: true, revoke_reason: "申訴成立", revoked_at: "2026-11-11T10:00:00+08:00" })] }) });
    setupTab();
    const rows = (await screen.findAllByRole("listitem")).map((li) => li.textContent ?? "");
    expect(rows).toHaveLength(2);
    expect(rows[0]).toContain("未到場");
    expect(rows[0]).toContain("場地預約");
    expect(rows[0]).toContain("2026/11/10 19:15");
    expect(rows[0]).toContain("有效");
    expect(rows[1]).toContain("已撤銷");
    expect(rows[1]).toContain("撤銷原因：申訴成立");
    expect(vi.mocked(api.GET)).toHaveBeenCalledWith("/api/v1/violations");
  });

  it("空狀態顯示「沒有違規紀錄」", async () => {
    mock({ me: memberMe });
    setupTab();
    expect(await screen.findByText("沒有違規紀錄")).toBeTruthy();
  });

  it("載入失敗顯示錯誤訊息", async () => {
    mock({ me: memberMe, list: () => err(500, "INTERNAL_ERROR") });
    setupTab();
    expect((await screen.findByRole("alert")).textContent).toContain("系統發生錯誤");
  });
});

describe("員工違規撤銷頁 /s/violations", () => {
  it("麵包屑「會員查詢 → 違規撤銷」；網址帶 member_no 自動查詢並列出（含撤銷人）", async () => {
    mock({ list: () => res(200, { items: [vio(2), vio(1, { revoked: true, revoke_reason: "申訴成立", revoked_at: "2026-11-11T10:00:00+08:00", revoked_by_name: "王櫃台" })] }) });
    setupStaff();
    const crumbs = await screen.findByRole("navigation", { name: "麵包屑" });
    expect(crumbs.textContent).toBe("會員查詢 → 違規撤銷");
    expect(within(crumbs).getByRole("link", { name: "會員查詢" }).getAttribute("href")).toBe("/s/members");
    expect(await screen.findAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByText(/撤銷人：王櫃台/)).toBeTruthy();
    expect(vi.mocked(api.GET)).toHaveBeenCalledWith("/api/v1/violations", { params: { query: { member: "M000001" } } });
    // 已撤銷的不再有「撤銷」鈕
    expect(screen.getAllByRole("button", { name: /^撤銷違規/ })).toHaveLength(1);
  });

  it("手動輸入：格式錯誤就地提示且不查詢；小寫自動轉大寫；查無會員顯示「查無此會員」", async () => {
    mock({ list: () => err(404, "NOT_FOUND") });
    setupStaff("/s/violations");
    fireEvent.change(screen.getByLabelText("會員編號"), { target: { value: "abc" } });
    fireEvent.click(screen.getByRole("button", { name: "查詢" }));
    expect((await screen.findByRole("alert")).textContent).toContain("會員編號格式");
    expect(listCalls()).toBe(0);
    fireEvent.change(screen.getByLabelText("會員編號"), { target: { value: "m000009" } });
    fireEvent.click(screen.getByRole("button", { name: "查詢" }));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("查無此會員"));
    expect(vi.mocked(api.GET)).toHaveBeenCalledWith("/api/v1/violations", { params: { query: { member: "M000009" } } });
  });

  it("Story 7.4：頁面上方顯示點數與停權（營運主管也看得到）；用回應的會員內部 id 查詢", async () => {
    mock({ list: () => res(200, { member: brief, items: [vio(1)] }), suspension: () => res(200, { violation_points: 1, suspension_end_date: "2026-12-16" }) });
    setupStaff();
    const box = await screen.findByTestId("suspension-summary");
    expect(box.textContent).toContain("違規點數 1 點");
    expect(within(box).getByText("停權中")).toBeTruthy();
    expect(box.textContent).toContain("停權至 2026/12/16");
    expect(screen.getByText("王小明（M000001）")).toBeTruthy();
    expect(vi.mocked(api.GET)).toHaveBeenCalledWith("/api/v1/members/{member_id}/suspension", { params: { path: { member_id: 7 } } });
  });

  it("Story 7.4：沒有停權只顯示點數", async () => {
    mock({ list: () => res(200, { member: brief, items: [vio(1)] }), suspension: () => res(200, { violation_points: 3, suspension_end_date: null }) });
    setupStaff();
    const box = await screen.findByTestId("suspension-summary");
    expect(box.textContent).toContain("違規點數 3 點");
    expect(box.textContent).not.toContain("停權");
  });

  it("Story 7.4：摘要載入失敗時違規清單照常", async () => {
    mock({ list: () => res(200, { member: brief, items: [vio(1)] }), suspension: () => err(500, "INTERNAL_ERROR") });
    setupStaff();
    expect(await screen.findByText("無法載入違規點數與停權狀態")).toBeTruthy();
    expect(await screen.findAllByRole("listitem")).toHaveLength(1);
  });

  it("Story 7.4：撤銷成功後，停權摘要（與會員卡片共用的快取鍵）與違規清單都失效並重新查詢", async () => {
    let revoked = false;
    mock({
      list: () => res(200, { member: brief, items: [vio(1, revoked ? { revoked: true, revoke_reason: "申訴成立", revoked_at: "2026-11-11T10:00:00+08:00" } : {})] }),
      suspension: () => res(200, revoked ? { violation_points: 0, suspension_end_date: null } : { violation_points: 0, suspension_end_date: "2026-12-16" }),
      revoke: () => { revoked = true; return res(200, vio(1, { revoked: true })); },
    });
    const qc = setupStaff();
    expect((await screen.findByTestId("suspension-summary")).textContent).toContain("停權至 2026/12/16");
    expect(qc.getQueryState(memberSuspensionKey(7))?.isInvalidated).toBe(false);
    const dialog = await openDialog();
    fireEvent.change(within(dialog).getByLabelText("撤銷原因（必填）"), { target: { value: "申訴成立" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認撤銷" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    await waitFor(() => expect(screen.getByTestId("suspension-summary").textContent).not.toContain("停權"));
    expect(await screen.findByText("撤銷原因：申訴成立")).toBeTruthy();
  });

  it("沒有違規時顯示「沒有違規紀錄」", async () => {
    mock({});
    setupStaff();
    expect(await screen.findByText("沒有違規紀錄")).toBeTruthy();
  });

  async function openDialog() {
    fireEvent.click(await screen.findByRole("button", { name: /^撤銷違規/ }));
    return screen.findByRole("alertdialog");
  }

  it("撤銷要二次確認：點「撤銷」只開對話，尚未呼叫後端；返回則不撤銷", async () => {
    mock({ list: () => res(200, { items: [vio(1)] }) });
    setupStaff();
    const dialog = await openDialog();
    expect(within(dialog).getByText("撤銷違規")).toBeTruthy();
    expect(vi.mocked(api.POST)).not.toHaveBeenCalled();
    fireEvent.click(within(dialog).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(vi.mocked(api.POST)).not.toHaveBeenCalled();
  });

  it("原因空白：前端提示、不送出；對話保持開啟", async () => {
    mock({ list: () => res(200, { items: [vio(1)] }) });
    setupStaff();
    const dialog = await openDialog();
    fireEvent.change(within(dialog).getByLabelText("撤銷原因（必填）"), { target: { value: "   " } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認撤銷" }));
    expect((await within(dialog).findByRole("alert")).textContent).toContain("請填寫原因");
    expect(vi.mocked(api.POST)).not.toHaveBeenCalled();
    expect(screen.getByRole("alertdialog")).toBeTruthy();
  });

  it("後端回 REASON_REQUIRED：對話保持開啟、就地顯示錯誤；原因文字保留", async () => {
    mock({ list: () => res(200, { items: [vio(1)] }), revoke: () => err(422, "REASON_REQUIRED") });
    setupStaff();
    const dialog = await openDialog();
    fireEvent.change(within(dialog).getByLabelText("撤銷原因（必填）"), { target: { value: "x" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認撤銷" }));
    expect((await within(dialog).findByRole("alert")).textContent).toContain("請填寫原因");
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    expect((within(dialog).getByLabelText("撤銷原因（必填）") as HTMLTextAreaElement).value).toBe("x");
  });

  it("後端回 ALREADY_REVOKED：對話保持開啟、就地顯示「已撤銷」訊息，並重新查詢清單", async () => {
    mock({ list: () => res(200, { items: [vio(1)] }), revoke: () => err(409, "ALREADY_REVOKED") });
    setupStaff();
    const dialog = await openDialog();
    const before = listCalls();
    fireEvent.change(within(dialog).getByLabelText("撤銷原因（必填）"), { target: { value: "申訴成立" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認撤銷" }));
    expect((await within(dialog).findByRole("alert")).textContent).toContain("這筆違規紀錄已撤銷");
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
  });

  it("成功：送出原因、關閉對話、Toast「已撤銷違規」、清單重新查詢", async () => {
    let revoked = false;
    mock({
      list: () => res(200, { items: [vio(1, revoked ? { revoked: true, revoke_reason: "申訴成立", revoked_at: "2026-11-11T10:00:00+08:00", revoked_by_name: "fd" } : {})] }),
      revoke: () => { revoked = true; return res(200, vio(1, { revoked: true })); },
    });
    setupStaff();
    const dialog = await openDialog();
    const before = listCalls();
    fireEvent.change(within(dialog).getByLabelText("撤銷原因（必填）"), { target: { value: "申訴成立" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認撤銷" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(vi.mocked(api.POST)).toHaveBeenCalledWith("/api/v1/violations/{violation_id}/revoke", {
      params: { path: { violation_id: 1 } }, body: { reason: "申訴成立" },
    });
    expect(await screen.findByText("已撤銷違規")).toBeTruthy();
    await waitFor(() => expect(listCalls()).toBeGreaterThan(before));
    expect(await screen.findByText("撤銷原因：申訴成立")).toBeTruthy();
  });

  it("撤銷成功後讓整個違規清單快取失效（含會員「我的紀錄」違規分頁的快取）", async () => {
    mock({ list: () => res(200, { items: [vio(1)] }) });
    const qc = setupStaff();
    qc.setQueryData(MY_VIOLATIONS_KEY, [vio(1)]); // 模擬同一個 QueryClient 內會員分頁的快取
    expect(qc.getQueryState(MY_VIOLATIONS_KEY)?.isInvalidated).toBe(false);
    const dialog = await openDialog();
    fireEvent.change(within(dialog).getByLabelText("撤銷原因（必填）"), { target: { value: "申訴成立" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認撤銷" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    await waitFor(() => expect(qc.getQueryState(MY_VIOLATIONS_KEY)?.isInvalidated).toBe(true));
  });
});
