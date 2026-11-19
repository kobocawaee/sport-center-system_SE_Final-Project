// @vitest-environment jsdom
// Story 8.7：教練的課表頁與報名名單頁。
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import CoachRosterPage from "./CoachRosterPage";
import CoachSchedulePage from "./CoachSchedulePage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn() } }));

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
    end_at: "2026-11-20T11:00:00+08:00", status: "open", enrolled_count: members.length, seat_limit: 15, waitlist_count: 1, members,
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
