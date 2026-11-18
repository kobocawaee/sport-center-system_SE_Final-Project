// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import ClockPanel from "./ClockPanel";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));

const res = (status: number, data?: unknown) => ({ data, error: undefined, response: { status } });
const qc = new QueryClient();
const renderPanel = () => render(<QueryClientProvider client={qc}><ClockPanel /></QueryClientProvider>);
const NOW = "2026-11-05T10:05:30+08:00";

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("ClockPanel", () => {
  it("dev tools 未啟用（404）時不渲染任何東西", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(404) as never);
    const { container } = renderPanel();
    await waitFor(() => expect(api.GET).toHaveBeenCalled());
    expect(container.innerHTML).toBe("");
  });

  it("預設收合為「開發用 HH:MM」小標籤，固定右下角、手機寬度隱藏", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, { now: NOW }) as never);
    renderPanel();
    const tag = await screen.findByRole("button", { name: "展開時間控制（開發用）" });
    expect(tag.textContent).toBe("開發用 10:05");
    expect(screen.queryByLabelText("設定時間")).toBeNull();
    const dock = tag.parentElement!;
    expect(dock.className).toContain("fixed");
    expect(dock.className).toContain("bottom-4");
    expect(dock.className).toContain("right-4");
    expect(dock.className).toContain("hidden");
  });

  it("展開後顯示控制項，可用「收合」或 Esc 收合", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, { now: NOW }) as never);
    renderPanel();
    fireEvent.click(await screen.findByRole("button", { name: "展開時間控制（開發用）" }));
    expect(screen.getByLabelText("設定時間")).toBeTruthy();
    expect(screen.getByRole("button", { name: "觸發 tick" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "收合" }));
    expect(screen.queryByLabelText("設定時間")).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "展開時間控制（開發用）" }));
    fireEvent.keyDown(document, { key: "Escape" });
    expect(screen.queryByLabelText("設定時間")).toBeNull();
  });

  it("快轉與重設照原行為呼叫 POST /api/dev/clock", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, { now: NOW }) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { now: "2026-11-05T11:05:30+08:00" }) as never);
    renderPanel();
    fireEvent.click(await screen.findByRole("button", { name: "展開時間控制（開發用）" }));
    fireEvent.click(screen.getByRole("button", { name: "快轉（分鐘）" }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/dev/clock", { body: { action: "advance", minutes: 60 } }),
    );
    fireEvent.click(screen.getByRole("button", { name: "重設為真實時間" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledWith("/api/dev/clock", { body: { action: "reset" } }));
  });

  it("設定／快轉／重設成功後重新查詢所有資料；失敗時不重新查詢", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, { now: NOW }) as never);
    const spy = vi.spyOn(qc, "invalidateQueries");
    renderPanel();
    fireEvent.click(await screen.findByRole("button", { name: "展開時間控制（開發用）" }));
    vi.mocked(api.POST).mockResolvedValue(res(200, { now: "2026-11-05T11:05:30+08:00" }) as never);
    fireEvent.click(screen.getByRole("button", { name: "快轉（分鐘）" }));
    await waitFor(() => expect(spy).toHaveBeenCalledTimes(1));
    fireEvent.click(screen.getByRole("button", { name: "重設為真實時間" }));
    await waitFor(() => expect(spy).toHaveBeenCalledTimes(2));
    vi.mocked(api.POST).mockResolvedValue({ data: undefined, error: { error: {} }, response: { status: 500 } } as never);
    fireEvent.click(screen.getByRole("button", { name: "重設為真實時間" }));
    await screen.findByText("操作失敗");
    expect(spy).toHaveBeenCalledTimes(2);
  });
});
