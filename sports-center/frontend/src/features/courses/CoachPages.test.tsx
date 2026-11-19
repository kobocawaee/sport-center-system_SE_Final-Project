// @vitest-environment jsdom
// Story 8.7：教練的課表頁與報名名單頁。
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import CoachRosterPage from "./CoachRosterPage";
import CoachSchedulePage from "./CoachSchedulePage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const wrap = (path: string) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/s/schedule" element={<CoachSchedulePage />} />
          <Route path="/s/schedule/:sessionId" element={<CoachRosterPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
};
const session = (id: number, extra: Record<string, unknown> = {}) => ({
  id, course_id: 1, course_name: "瑜珈入門", classroom_id: 30, classroom_name: "韻律教室", session_date: "2026-11-20",
  start_at: "2026-11-20T10:00:00+08:00", end_at: "2026-11-20T11:00:00+08:00", status: "open",
  enrolled_count: 2, seat_limit: 15, waitlist_count: 1, ...extra,
});

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("教練課表頁", () => {
  it("列出場次、人數摘要與名單連結", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, [session(7)]) as never);
    wrap("/s/schedule");
    const table = await screen.findByRole("table", { name: "我的授課場次" });
    expect(within(table).getByText("瑜珈入門")).toBeTruthy();
    expect(within(table).getByText("2／15")).toBeTruthy();
    expect(within(table).getByText("韻律教室")).toBeTruthy();
    expect(within(table).getByRole("link", { name: /^查看名單 瑜珈入門/ }).getAttribute("href")).toBe("/s/schedule/7");
  });

  it("沒有場次：顯示空狀態", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, []) as never);
    wrap("/s/schedule");
    expect(await screen.findByText("近期沒有您的授課場次")).toBeTruthy();
  });
});

describe("教練名單頁", () => {
  const roster = (members: unknown[]) => ({
    session_id: 7, course_name: "瑜珈入門", classroom_name: "韻律教室", start_at: "2026-11-20T10:00:00+08:00",
    end_at: "2026-11-20T11:00:00+08:00", status: "open", enrolled_count: members.length, seat_limit: 15, waitlist_count: 1, roll_call_open: false, members,
  });

  it("摘要與名單欄位順序為會員編號→姓名→出缺席，不顯示其他個資", async () => {
    vi.mocked(api.GET).mockResolvedValue(
      res(200, roster([
        { enrollment_id: 1, member_no: "M000001", name: "王小明", status: "enrolled" },
        { enrollment_id: 2, member_no: "M000002", name: "李小華", status: "absent" },
      ])) as never,
    );
    wrap("/s/schedule/7");
    const table = await screen.findByRole("table", { name: "報名名單" });
    expect(screen.getByLabelText("人數摘要").textContent).toBe("已報名 2／名額 15，候補 1");
    expect(within(table).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["會員編號", "姓名", "出缺席"]);
    const cells = within(within(table).getAllByRole("row")[2]).getAllByRole("cell").map((c) => c.textContent);
    expect(cells).toEqual(["M000002", "李小華", "缺席"]);
  });

  it("出缺席標籤依 EXPERIENCE.md 報名狀態字典：已報名／出席／缺席", async () => {
    vi.mocked(api.GET).mockResolvedValue(
      res(200, roster([
        { enrollment_id: 1, member_no: "M000001", name: "王小明", status: "enrolled" },
        { enrollment_id: 2, member_no: "M000002", name: "李小華", status: "attended" },
        { enrollment_id: 3, member_no: "M000003", name: "陳小美", status: "absent" },
      ])) as never,
    );
    wrap("/s/schedule/7");
    const table = await screen.findByRole("table", { name: "報名名單" });
    const last = (i: number) => within(within(table).getAllByRole("row")[i]).getAllByRole("cell")[2].textContent;
    expect([last(1), last(2), last(3)]).toEqual(["已報名", "出席", "缺席"]);
  });

  it("場次已停課：顯示「此場次已停課」與 danger 徽章；開課時不顯示", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, { ...roster([]), status: "cancelled" }) as never);
    wrap("/s/schedule/7");
    expect(await screen.findByText(/此場次已停課/)).toBeTruthy();
    expect(screen.getByText("停課", { selector: "span" }).className).toContain("bg-danger-tint");
    cleanup();
    vi.mocked(api.GET).mockResolvedValue(res(200, roster([])) as never);
    wrap("/s/schedule/7");
    await screen.findByText("目前沒有已報名的會員");
    expect(screen.queryByText(/此場次已停課/)).toBeNull();
  });

  it("無人報名：顯示空狀態而不畫表格", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, roster([])) as never);
    wrap("/s/schedule/7");
    expect(await screen.findByText("目前沒有已報名的會員")).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("他人場次（404）：只顯示找不到，不洩漏存在性", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(404, undefined, { error: { code: "NOT_FOUND", message: "x", details: {} } }) as never);
    wrap("/s/schedule/9");
    expect((await screen.findByRole("alert")).textContent).toBe("找不到這個場次");
  });
});

describe("教練點名（Story 8.8）", () => {
  const members = (extra: Record<string, unknown>[] = []) => [
    { enrollment_id: 1, member_no: "M000001", name: "王小明", status: "enrolled" },
    { enrollment_id: 2, member_no: "M000002", name: "李小華", status: "absent" },
    ...extra,
  ];
  const rosterOf = (open: boolean, ms = members()) => ({
    session_id: 7, course_name: "瑜珈入門", classroom_name: "韻律教室", start_at: "2026-11-20T10:00:00+08:00",
    end_at: "2026-11-20T11:00:00+08:00", status: "open", enrolled_count: ms.length, seat_limit: 15, waitlist_count: 0,
    roll_call_open: open, members: ms,
  });

  it("窗口外：只顯示狀態文字，沒有切換與送出鈕", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, rosterOf(false)) as never);
    wrap("/s/schedule/7");
    await screen.findByRole("table", { name: "報名名單" });
    expect(screen.queryByRole("button", { name: "送出點名" })).toBeNull();
    expect(screen.queryByRole("button", { name: "出席" })).toBeNull();
  });

  it("窗口內：只送有變動者；成功後顯示「已撤銷違規」並更新出席、缺席人數", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce(res(200, rosterOf(true)) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { session_id: 7, revoked_enrollment_ids: [2] }) as never);
    wrap("/s/schedule/7");
    const table = await screen.findByRole("table", { name: "報名名單" });
    const submit = screen.getByRole("button", { name: "送出點名" }) as HTMLButtonElement;
    expect(submit.disabled).toBe(true);
    fireEvent.click(within(within(table).getByRole("group", { name: "王小明 出缺席" })).getByRole("button", { name: "缺席" }));
    fireEvent.click(within(within(table).getByRole("group", { name: "李小華 出缺席" })).getByRole("button", { name: "出席" }));
    vi.mocked(api.GET).mockResolvedValue(
      res(200, rosterOf(true, [
        { enrollment_id: 1, member_no: "M000001", name: "王小明", status: "absent" },
        { enrollment_id: 2, member_no: "M000002", name: "李小華", status: "attended" },
      ])) as never,
    );
    fireEvent.click(submit);
    await waitFor(() => expect(screen.getByLabelText("出缺席摘要").textContent).toBe("出席 1、缺席 1"));
    expect(vi.mocked(api.POST).mock.calls[0][1]).toMatchObject({
      body: { marks: [{ enrollment_id: 1, result: "absent" }, { enrollment_id: 2, result: "attended" }] },
    });
    expect(screen.getByRole("status").textContent).toContain("已撤銷違規");
  });

  it("尚未開放：後端回 ROLL_CALL_NOT_OPEN 時顯示專屬文案", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, rosterOf(true)) as never);
    vi.mocked(api.POST).mockResolvedValue(res(422, undefined, { error: { code: "ROLL_CALL_NOT_OPEN", message: "x", details: {} } }) as never);
    wrap("/s/schedule/7");
    const table = await screen.findByRole("table", { name: "報名名單" });
    fireEvent.click(within(within(table).getByRole("group", { name: "王小明 出缺席" })).getByRole("button", { name: "出席" }));
    fireEvent.click(screen.getByRole("button", { name: "送出點名" }));
    expect((await screen.findByRole("alert")).textContent).toBe("開始前 30 分鐘才開放點名");
  });

  it("已截止：後端回 ROLL_CALL_CLOSED 時顯示文案，並重抓名單讓切換收起", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce(res(200, rosterOf(true)) as never);
    vi.mocked(api.POST).mockResolvedValue(res(422, undefined, { error: { code: "ROLL_CALL_CLOSED", message: "x", details: {} } }) as never);
    wrap("/s/schedule/7");
    const table = await screen.findByRole("table", { name: "報名名單" });
    fireEvent.click(within(within(table).getByRole("group", { name: "王小明 出缺席" })).getByRole("button", { name: "出席" }));
    vi.mocked(api.GET).mockResolvedValue(res(200, rosterOf(false)) as never);
    fireEvent.click(screen.getByRole("button", { name: "送出點名" }));
    expect((await screen.findByRole("alert")).textContent).toBe("這個場次的點名已截止");
    await waitFor(() => expect(screen.queryByRole("button", { name: "送出點名" })).toBeNull());
    expect(vi.mocked(api.GET).mock.calls.length).toBeGreaterThanOrEqual(2);
  });

  it("再次送出時清掉上一次的「已撤銷違規」提示", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, rosterOf(true)) as never);
    vi.mocked(api.POST).mockResolvedValueOnce(res(200, { session_id: 7, revoked_enrollment_ids: [2] }) as never);
    wrap("/s/schedule/7");
    const table = await screen.findByRole("table", { name: "報名名單" });
    fireEvent.click(within(within(table).getByRole("group", { name: "李小華 出缺席" })).getByRole("button", { name: "出席" }));
    fireEvent.click(screen.getByRole("button", { name: "送出點名" }));
    await waitFor(() => expect(screen.getByRole("status").textContent).toContain("已撤銷違規"));
    vi.mocked(api.POST).mockResolvedValueOnce(res(200, { session_id: 7, revoked_enrollment_ids: [] }) as never);
    fireEvent.click(within(within(table).getByRole("group", { name: "王小明 出缺席" })).getByRole("button", { name: "缺席" }));
    fireEvent.click(screen.getByRole("button", { name: "送出點名" }));
    await waitFor(() => expect(screen.queryByRole("status")).toBeNull());
  });
});
