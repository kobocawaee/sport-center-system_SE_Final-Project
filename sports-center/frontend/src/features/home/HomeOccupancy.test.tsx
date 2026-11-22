// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { HomeOccupancy } from "./HomeOccupancy";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn() } }));

// 占比 0.3／0.4／0.75／滿載／超載；門檻 0.4、0.75 取「剛好等於」以擋住邊界被改動
const items = [
  { venue_id: 1, name: "場甲", current: 18, capacity: 60 },
  { venue_id: 2, name: "場乙", current: 24, capacity: 60 },
  { venue_id: 3, name: "場丙", current: 30, capacity: 40 },
  { venue_id: 4, name: "場丁", current: 40, capacity: 40 },
  { venue_id: 5, name: "場戊", current: 45, capacity: 40 },
];

function renderIt() {
  vi.mocked(api.GET).mockResolvedValue({ data: items, error: undefined, response: { status: 200, ok: true } } as never);
  const qc = new QueryClient();
  return render(
    <QueryClientProvider client={qc}>
      <HomeOccupancy />
    </QueryClientProvider>,
  );
}

const card = (name: string) => screen.getByText(name).closest("li")!;
const bar = (li: HTMLElement) => li.querySelector<HTMLElement>('[aria-hidden="true"] > div')!;

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("HomeOccupancy 提示與進度條", () => {
  it("依占比給提示文字與顏色：<0.4 很空、≥0.4 適中、≥0.75 人有點多、滿載額滿", async () => {
    renderIt();
    await screen.findByText("18／60");
    expect(within(card("場甲")).getByText("還很空，現在去剛好")).toBeTruthy();
    expect(bar(card("場甲")).className).toContain("bg-success");
    expect(within(card("場乙")).getByText("人數適中")).toBeTruthy();
    expect(bar(card("場乙")).className).toContain("bg-success");
    expect(within(card("場丙")).getByText("人有點多")).toBeTruthy();
    expect(bar(card("場丙")).className).toContain("bg-warning");
    expect(within(card("場丁")).getByText("目前已額滿，請稍後再來")).toBeTruthy();
    expect(bar(card("場丁")).className).toContain("bg-destructive");
  });

  it("進度條寬度＝占比百分比，超載時上限 100%；已滿另有文字「已滿」", async () => {
    renderIt();
    await screen.findByText("18／60");
    expect(bar(card("場甲")).style.width).toBe("30%");
    expect(bar(card("場丙")).style.width).toBe("75%");
    expect(bar(card("場戊")).style.width).toBe("100%"); // 45/40 不得超過 100%
    expect(within(card("場丁")).getByText("已滿")).toBeTruthy();
    expect(within(card("場丙")).queryByText("已滿")).toBeNull();
  });
});
