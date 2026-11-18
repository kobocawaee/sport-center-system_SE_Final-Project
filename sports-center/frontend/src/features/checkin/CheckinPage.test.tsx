// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import CheckinPage from "./CheckinPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const me: Me = { kind: "staff", id: 1, role: "front_desk", permissions: ["venue_checkin"] };
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });
const cand = (id: number, inWindow = true) => ({
  id, venue: { id: 1, name: "羽球場A" }, use_date: "2026-11-05",
  start_at: "2026-11-05T19:00:00+08:00", end_at: "2026-11-05T20:00:00+08:00",
  window_start: "2026-11-05T18:45:00+08:00", window_end: "2026-11-05T19:15:00+08:00", in_window: inWindow,
});
const found = (cs = [cand(5)]) => res(200, { member: { id: 1, member_no: "M000001", name: "王小明" }, server_now: "2026-11-05T19:00:00+08:00", candidates: cs });

let candidates: () => unknown = () => found();
let checkin: () => unknown = () => res(200, { id: 5, status: "in_use" });

function setup() {
  vi.mocked(api.GET).mockImplementation((async (path: string) =>
    path === "/api/v1/auth/me" ? res(200, me) : candidates()) as never);
  vi.mocked(api.POST).mockImplementation((async () => checkin()) as never);
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter>
        <AuthProvider>
          <CheckinPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function search(no = "M000001") {
  fireEvent.change(screen.getByLabelText("會員編號"), { target: { value: no } });
  fireEvent.click(screen.getByRole("button", { name: "查詢" }));
}

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
  candidates = () => found();
  checkin = () => res(200, { id: 5, status: "in_use" });
});

describe("CheckinPage", () => {
  it("查詢後列出候選；點交成功顯示「點交完成」、播報到 status 容器、留一筆最近結果", async () => {
    setup();
    await search();
    fireEvent.click(await screen.findByRole("button", { name: "點交：羽球場A 19:00–20:00" }));
    expect(await screen.findByText("點交完成")).toBeTruthy();
    expect(screen.getByRole("status").textContent).toContain("點交完成");
    expect(screen.getByRole("alert").textContent).toBe("");
    expect(screen.getByText(/王小明 羽球場A 19:00–20:00：點交完成/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /點交：/ })).toBeNull(); // 已點交者從清單移除
  });

  it("太早：顯示建議「請於 18:45 起辦理。」，播報到 alert", async () => {
    checkin = () => fail(422, "CHECKIN_WINDOW_CLOSED", { reason: "too_early", window_start: "2026-11-05T18:45:00+08:00", window_end: "2026-11-05T19:15:00+08:00" });
    setup();
    await search();
    fireEvent.click(await screen.findByRole("button", { name: /點交：/ }));
    expect(await screen.findByText("請於 18:45 起辦理。")).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain("請於 18:45 起辦理。");
  });

  it("太晚：只顯示可點交時間，不給建議", async () => {
    checkin = () => fail(422, "CHECKIN_WINDOW_CLOSED", { reason: "too_late", window_start: "2026-11-05T18:45:00+08:00", window_end: "2026-11-05T19:15:00+08:00" });
    setup();
    await search();
    fireEvent.click(await screen.findByRole("button", { name: /點交：/ }));
    const p = await screen.findByTestId("scan-result-deny");
    expect(p.textContent).toContain("可點交時間為 18:45–19:15");
    expect(p.textContent).not.toContain("起辦理");
  });

  it("非已確認：以狀態徽章顯示；只有 pending_payment 給建議行", async () => {
    checkin = () => fail(422, "RESERVATION_NOT_CONFIRMED", { reservation_status: "pending_payment" });
    setup();
    await search();
    fireEvent.click(await screen.findByRole("button", { name: /點交：/ }));
    const p = await screen.findByTestId("scan-result-deny");
    expect(p.textContent).toContain("待繳費");
    expect(p.textContent).toContain("請會員先在線上完成付款（櫃台無法代收）。");
    cleanup();
    checkin = () => fail(422, "RESERVATION_NOT_CONFIRMED", { reservation_status: "in_use" });
    setup();
    await search();
    fireEvent.click(await screen.findByRole("button", { name: /點交：/ }));
    const q = await screen.findByTestId("scan-result-deny");
    expect(q.textContent).toContain("使用中");
    expect(q.textContent).not.toContain("櫃台無法代收");
    expect(screen.queryByRole("button", { name: /點交：/ })).toBeNull(); // 已非已確認，自清單移除
  });

  it("查無可點交：顯示訊息與建議行；會員不存在顯示找不到", async () => {
    candidates = () => fail(404, "NO_CHECKIN_CANDIDATE");
    setup();
    await search();
    const p = await screen.findByTestId("scan-result-deny");
    expect(p.textContent).toContain("查無可點交的場地預約");
    expect(p.textContent).toContain("請確認會員編號");
    cleanup();
    candidates = () => fail(404, "NOT_FOUND");
    setup();
    await search("M999999");
    expect((await screen.findByTestId("scan-result-deny")).textContent).toContain("找不到指定的資料");
  });

  it("網路失敗：顯示「連線失敗，尚未確認是否已完成」，不自動重送，按「重送」才再送", async () => {
    let n = 0;
    checkin = () => {
      n += 1;
      if (n === 1) throw new TypeError("Failed to fetch");
      return res(200, { id: 5, status: "in_use" });
    };
    setup();
    await search();
    fireEvent.click(await screen.findByRole("button", { name: /點交：/ }));
    expect((await screen.findByTestId("scan-result-deny")).textContent).toContain("連線失敗，尚未確認是否已完成");
    expect(vi.mocked(api.POST)).toHaveBeenCalledTimes(1);
    expect((screen.getByLabelText("會員編號") as HTMLInputElement).value).toBe("M000001"); // 保留輸入
    fireEvent.click(screen.getByRole("button", { name: "重送" }));
    expect(await screen.findByText("點交完成")).toBeTruthy();
    expect(vi.mocked(api.POST)).toHaveBeenCalledTimes(2);
  });

  it("只保留最近 5 筆；空白會員編號提示且不送出", async () => {
    candidates = () => fail(404, "NO_CHECKIN_CANDIDATE");
    setup();
    fireEvent.click(screen.getByRole("button", { name: "查詢" }));
    expect(screen.getByText("請輸入會員編號")).toBeTruthy();
    expect(vi.mocked(api.GET).mock.calls.filter((c) => c[0] !== "/api/v1/auth/me")).toHaveLength(0);
    for (let i = 1; i <= 6; i++) {
      await search(`M00000${i}`);
      await waitFor(() => expect(screen.getByText(new RegExp(`查詢 M00000${i}：`))).toBeTruthy());
    }
    expect(screen.queryByText(/查詢 M000001：/)).toBeNull();
    expect(screen.getAllByText(/查詢 M00000\d：/)).toHaveLength(5);
  });
});
