// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { StaffShell } from "../staff/StaffShell";
import { OccupancyChip } from "./OccupancyChip";
import { OccupancySection } from "./OccupancySection";
import { OccupancyStatusRegion } from "./OccupancyStatusRegion";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn() } }));
vi.mock("../auth/AuthProvider", () => ({
  useAuth: () => ({ me: { kind: "staff", id: 1, role: "front_desk", permissions: [] }, logout: vi.fn() }),
}));

const item = (id: number, name: string, current: number, capacity: number) => ({ venue_id: id, name, current, capacity });
const GYM = item(1, "健身房", 42, 60);
const POOL = item(2, "泳池", 0, 40);
const YOGA = item(3, "重訓區", 10, 30);
const ok = (data: unknown) => ({ data, error: undefined, response: { ok: true, status: 200 } });
const fail = () => ({ data: undefined, error: undefined, response: { ok: false, status: 500 } });
const calls = () => vi.mocked(api.GET).mock.calls.length;

function renderWith(ui: React.ReactNode) {
  const qc = new QueryClient();
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  );
}

/** 推進假計時器並讓 Promise 與 React 更新結算。 */
const tick = (ms: number) =>
  act(async () => {
    await vi.advanceTimersByTimeAsync(ms);
    await vi.advanceTimersByTimeAsync(1); // react-query 以 setTimeout(0) 通知畫面，須再推進一下
  });

beforeEach(() => vi.useFakeTimers());
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.resetAllMocks();
});

describe("在場人數元件", () => {
  it("顯示「42／60」，每 5 秒重新抓取一次", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([GYM, POOL]) as never);
    renderWith(<OccupancyChip />);
    await tick(0);
    expect(screen.getByText("42／60")).toBeTruthy();
    expect(calls()).toBe(1);
    await tick(4990);
    expect(calls()).toBe(1);
    await tick(10);
    expect(calls()).toBe(2);
    await tick(5000);
    expect(calls()).toBe(3);
  });

  it("1～2 個場地不出現「+N」", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([GYM, POOL]) as never);
    renderWith(<OccupancyChip />);
    await tick(0);
    expect(screen.queryByRole("button", { name: /查看全部場地在場人數/ })).toBeNull();
  });

  it("超過 2 個場地：桌面並列前 2 個＋「+1」，Popover 非模態列出全部，Esc 關閉並回焦", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([GYM, POOL, YOGA]) as never);
    renderWith(<OccupancyChip />);
    await tick(0);
    // 並列的只有前 2 個；第 3 個在 Popover 打開前不在畫面上
    expect(screen.queryByText("重訓區")).toBeNull();
    const more = screen.getByRole("button", { name: "查看全部場地在場人數（還有 1 個場地）" });
    expect(more.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(more);
    expect(more.getAttribute("aria-expanded")).toBe("true");
    expect(screen.getByText("重訓區")).toBeTruthy();
    expect(screen.queryByRole("dialog")).toBeNull(); // 非模態：不設 dialog 語意
    fireEvent.keyDown(document.activeElement ?? document.body, { key: "Escape" });
    await tick(0);
    expect(screen.queryByText("重訓區")).toBeNull();
    expect(document.activeElement).toBe(more);
  });

  it("手機：「在場人數」按鈕開 modal Sheet 列出全部場地", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([GYM, POOL, YOGA]) as never);
    renderWith(<OccupancyChip />);
    await tick(0);
    const btn = screen.getByRole("button", { name: "在場人數" });
    expect(btn.getAttribute("aria-expanded")).toBe("false");
    expect(btn.textContent).not.toMatch(/\d/); // 按鈕不顯示數字
    fireEvent.click(btn);
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).getByText("重訓區")).toBeTruthy();
    expect(within(dialog).getByText("10／30")).toBeTruthy();
    fireEvent.keyDown(dialog, { key: "Escape" });
    await tick(0);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("手機 Sheet 有「關閉」鈕；首次載入就失敗時不誤報「沒有開放的場地」", async () => {
    vi.mocked(api.GET).mockResolvedValue(fail() as never);
    renderWith(<OccupancyChip />);
    await tick(0);
    fireEvent.click(screen.getByRole("button", { name: "在場人數" }));
    const dialog = screen.getByRole("dialog");
    expect(within(dialog).queryByText("目前沒有開放的入場制場地")).toBeNull();
    expect(within(dialog).getByText("更新失敗")).toBeTruthy();
    fireEvent.click(within(dialog).getByRole("button", { name: "關閉" }));
    await tick(0);
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  it("已滿時另顯示「已滿」文字", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([item(1, "健身房", 60, 60), POOL]) as never);
    renderWith(<OccupancyChip />);
    await tick(0);
    expect(screen.getByText("60／60")).toBeTruthy();
    expect(screen.getByText("已滿")).toBeTruthy();
  });

  it("輪詢失敗保留最後值並標示「更新失敗」，恢復後消失", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce(ok([GYM]) as never).mockResolvedValueOnce(fail() as never);
    renderWith(<OccupancyChip />);
    await tick(0);
    await tick(5000);
    expect(screen.getByText("42／60")).toBeTruthy();
    expect(screen.getAllByText("更新失敗").length).toBeGreaterThan(0);
    vi.mocked(api.GET).mockResolvedValue(ok([item(1, "健身房", 43, 60)]) as never);
    await tick(5000);
    expect(screen.getByText("43／60")).toBeTruthy();
    expect(screen.queryByText("更新失敗")).toBeNull();
  });

  it("桌面並列與手機按鈕以 lg（1024px）切換，不用 sm", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([GYM, POOL, YOGA]) as never);
    renderWith(<OccupancyChip />);
    await tick(0);
    expect(screen.getByTestId("occupancy-desktop").className).toMatch(/\bhidden\b.*\blg:flex\b/);
    expect(screen.getByTestId("occupancy-compact").className).toContain("lg:hidden");
    expect(screen.getByTestId("occupancy-chip").innerHTML).not.toMatch(/\bsm:/);
  });

  it("chip 與彈出清單都不設 live region", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([GYM, POOL, YOGA]) as never);
    const { container } = renderWith(<OccupancyChip />);
    await tick(0);
    expect(container.querySelector("[aria-live],[role=status],[role=alert]")).toBeNull();
  });
});

describe("polite 狀態區", () => {
  const region = () => screen.getByRole("status");

  it("首輪載入不播報；只在變已滿、解除已滿、更新失敗時寫入", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([item(1, "健身房", 59, 60)]) as never);
    renderWith(<OccupancyStatusRegion />);
    await tick(0);
    expect(region().textContent).toBe("");

    vi.mocked(api.GET).mockResolvedValue(ok([item(1, "健身房", 60, 60)]) as never);
    await tick(5000);
    expect(region().textContent).toBe("健身房已滿");

    // 人數變動但狀態不變：不重寫
    vi.mocked(api.GET).mockResolvedValue(ok([item(1, "健身房", 60, 60)]) as never);
    await tick(5000);
    expect(region().textContent).toBe("健身房已滿");

    vi.mocked(api.GET).mockResolvedValue(ok([item(1, "健身房", 59, 60)]) as never);
    await tick(5000);
    expect(region().textContent).toBe("健身房已解除已滿");

    vi.mocked(api.GET).mockResolvedValue(fail() as never);
    await tick(5000);
    expect(region().textContent).toBe("在場人數更新失敗");
  });

  it("失敗→恢復→再失敗：第二次失敗仍會重新播報（恢復時先清空）", async () => {
    vi.mocked(api.GET).mockResolvedValueOnce(ok([GYM]) as never).mockResolvedValueOnce(fail() as never);
    renderWith(<OccupancyStatusRegion />);
    await tick(0);
    await tick(5000);
    expect(region().textContent).toBe("在場人數更新失敗");
    vi.mocked(api.GET).mockResolvedValue(ok([GYM]) as never);
    await tick(5000);
    expect(region().textContent).toBe(""); // 恢復後清空，下次失敗才是內容改變
    vi.mocked(api.GET).mockResolvedValue(fail() as never);
    await tick(5000);
    expect(region().textContent).toBe("在場人數更新失敗");
  });

  it("未滿時人數增減不播報", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([GYM]) as never);
    renderWith(<OccupancyStatusRegion />);
    await tick(0);
    vi.mocked(api.GET).mockResolvedValue(ok([item(1, "健身房", 50, 60)]) as never);
    await tick(5000);
    expect(region().textContent).toBe("");
  });
});

describe("首頁區塊與員工殼", () => {
  it("首頁區塊直接列出全部場地", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([GYM, POOL, YOGA]) as never);
    renderWith(<OccupancySection />);
    await tick(0);
    expect(screen.getByRole("heading", { name: "目前在場人數" })).toBeTruthy();
    for (const t of ["健身房", "泳池", "重訓區", "42／60", "0／40", "10／30"]) expect(screen.getByText(t)).toBeTruthy();
  });

  it("沒有開放的入場制場地時顯示說明", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([]) as never);
    renderWith(<OccupancySection />);
    await tick(0);
    expect(screen.getByText("目前沒有開放的入場制場地")).toBeTruthy();
  });

  it("員工殼頂部細列使用同一個元件（桌面並列＋手機按鈕）並含 polite 狀態區", async () => {
    vi.mocked(api.GET).mockResolvedValue(ok([GYM, POOL, YOGA]) as never);
    renderWith(
      <StaffShell>
        <p>內容</p>
      </StaffShell>,
    );
    await tick(0);
    expect(screen.getByText("42／60")).toBeTruthy();
    expect(screen.getByRole("button", { name: "查看全部場地在場人數（還有 1 個場地）" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "在場人數" })).toBeTruthy();
    expect(screen.getAllByRole("status")).toHaveLength(1);
  });
});
