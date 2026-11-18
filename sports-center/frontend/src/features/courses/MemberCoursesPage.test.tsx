// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import MemberCoursesPage from "./MemberCoursesPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const session = (id: number, remaining: number, amount = 400) => ({
  id, course_id: 1, course_name: "瑜珈入門", coach_id: 20, coach_name: "教練一", classroom_id: 30, classroom_name: "韻律教室",
  session_date: "2026-11-20", start_at: "2026-11-20T10:00:00+08:00", end_at: "2026-11-20T11:00:00+08:00", status: "open",
  remaining_seats: remaining, amount_payable: amount,
});

function setup(result: unknown) {
  vi.mocked(api.GET).mockResolvedValue(result as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <MemberCoursesPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("會員課程場次頁（Story 8.3）", () => {
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("列出教練、教室、時間、剩餘名額與後端算的實付金額；報名連到模擬付款頁", async () => {
    setup(res(200, [session(7, 2, 200)]));
    const list = await screen.findByRole("list", { name: "課程場次列表" });
    expect(within(list).getByText("剩 2 名")).toBeTruthy();
    expect(within(list).getByText(/2026\/11\/20 10:00–11:00｜韻律教室｜教練 教練一/)).toBeTruthy();
    expect(within(list).getByText("NT$ 200")).toBeTruthy();
    const link = within(list).getByRole("link", { name: /^報名 瑜珈入門/ });
    expect(link.getAttribute("href")).toBe("/pay?source_type=enrollment&target=7&return_to=%2Fm%2Fcourses");
  });

  it("額滿只顯示「額滿」徽章，沒有報名也沒有加入候補（候補待 Story 8.4）", async () => {
    setup(res(200, [session(7, 0)]));
    const list = await screen.findByRole("list", { name: "課程場次列表" });
    expect(within(list).getByText("額滿")).toBeTruthy();
    expect(within(list).queryByRole("link")).toBeNull();
    expect(screen.queryByText(/候補/)).toBeNull();
  });

  it("沒有場次：顯示「目前沒有開放報名的場次」", async () => {
    setup(res(200, []));
    expect(await screen.findByText("目前沒有開放報名的場次")).toBeTruthy();
  });

  it("載入失敗：role=alert 顯示中文訊息", async () => {
    setup(res(500, undefined, { error: { code: "INTERNAL_ERROR", message: "x", details: {} } }));
    expect((await screen.findByRole("alert")).textContent).not.toBe("");
  });
});
