// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { FloorMap } from "./FloorMap";
import { FLOOR_MAPS, matchZone, type FloorId } from "./floorMapData";

afterEach(cleanup);

const highlighted = (c: HTMLElement) => [...c.querySelectorAll("[data-highlighted]")].map((g) => g.getAttribute("data-zone"));

describe("FloorMap", () => {
  it.each([
    ["3F", ["羽球場A", "羽球場B", "桌球室"]],
    ["4F", ["瑜伽教室", "飛輪教室"]],
    ["2F", ["健身房", "有氧區", "跑步機、飛輪車", "重量訓練區", "自由重量區", "伸展區", "更衣室", "淋浴間", "置物櫃"]],
    ["B1", ["泳池", "標準水道", "兒童戲水區", "更衣室", "淋浴間", "置物櫃", "救生員座位"]],
  ] as [FloorId, string[]][])("%s：role=img 並有中文 aria-label，圖中標出樓層與場地名稱，另有文字清單", (floor, names) => {
    const { container } = render(<FloorMap floor={floor} />);
    const img = screen.getByRole("img");
    expect(img.getAttribute("aria-label")).toContain(`${floor} 樓層示意圖`);
    const svgText = container.querySelector("svg")!.textContent!;
    expect(svgText).toContain(floor);
    for (const n of names) expect(svgText).toContain(n);
    for (const t of ["入口／電梯口", "電梯", "男廁", "女廁", "飲水機", "樓梯"]) expect(svgText).toContain(t);
    const details = container.querySelector("details")!;
    expect(within(details).getByText("這層有什麼")).toBeTruthy();
    for (const n of names.filter((x) => !x.includes("、"))) expect(details.textContent).toContain(n);
    expect(details.textContent).toContain("逃生樓梯：右上角");
    expect(highlighted(container)).toEqual([]);
  });

  it("每層的外框、電梯、廁所、飲水機、入口位置相同，只換內部配置", () => {
    const pick = (f: FloorId) => {
      const { container, unmount } = render(<FloorMap floor={f} />);
      const svg = container.querySelector("svg")!;
      const core = [...svg.querySelectorAll("g[transform], rect[stroke-width='6']")].map(
        (e) => e.getAttribute("transform") ?? `${e.getAttribute("x")},${e.getAttribute("y")},${e.getAttribute("width")},${e.getAttribute("height")}`,
      );
      const vb = svg.getAttribute("viewBox");
      unmount();
      return { core, vb };
    };
    const base = pick("3F");
    expect(base.core.length).toBeGreaterThan(8);
    for (const f of ["4F", "2F", "B1"] as FloorId[]) expect(pick(f)).toEqual(base);
  });

  it("傳入場地名稱：該區塊有加粗外框與「目前選擇」標籤（不只靠顏色），其他區塊沒有；清單與 aria-label 同步標示", () => {
    const { container } = render(<FloorMap floor="3F" highlight="羽球場B" />);
    expect(highlighted(container)).toEqual(["羽球場B"]);
    const g = container.querySelector('[data-zone="羽球場B"]')!;
    expect(g.textContent).toContain("目前選擇");
    expect(g.querySelector("rect")!.getAttribute("stroke-width")).toBe("5");
    expect(container.querySelector('[data-zone="羽球場A"]')!.textContent).not.toContain("目前選擇");
    expect(container.querySelector('[data-zone="羽球場A"] rect')!.getAttribute("stroke-width")).toBe("2");
    expect(screen.getByRole("img").getAttribute("aria-label")).toContain("目前選擇：羽球場B");
    expect(container.querySelector("details")!.textContent).toContain("羽球場B（目前選擇）");
  });

  it("「目前選擇」徽章不蓋到 2F／B1 的細分區，且文字放得進徽章", () => {
    for (const [floor, zone] of [["2F", "健身房"], ["B1", "泳池"]] as [FloorId, string][]) {
      const { container, unmount } = render(<FloorMap floor={floor} highlight={zone} />);
      const g = container.querySelector(`[data-zone="${zone}"]`)!;
      const badge = [...g.querySelectorAll("rect")].find((r) => r.getAttribute("class") === "fill-foreground")!;
      const bottom = Number(badge.getAttribute("y")) + Number(badge.getAttribute("height"));
      const partTops = FLOOR_MAPS[floor].zones[0].parts!.map((p) => p.y);
      expect(bottom).toBeLessThanOrEqual(Math.min(...partTops));
      expect(Number(badge.getAttribute("width"))).toBeGreaterThanOrEqual(4 * 16 + 8); // 「目前選擇」4 字 × 16
      unmount();
    }
  });

  it("名稱含空白也能對到；對不到任何區塊、空值、undefined 都不高亮也不報錯", () => {
    expect(highlighted(render(<FloorMap floor="3F" highlight=" 羽球場 A " />).container)).toEqual(["羽球場A"]);
    cleanup();
    for (const h of ["不存在的教室", "", null, undefined, "有氧區"]) {
      const { container, unmount } = render(<FloorMap floor="3F" highlight={h} />);
      expect(highlighted(container)).toEqual([]);
      expect(screen.getByRole("img").getAttribute("aria-label")).not.toContain("目前選擇");
      unmount();
    }
    expect(matchZone(FLOOR_MAPS["4F"], "羽球場A")).toBeUndefined();
  });

  it("手機約 360px 寬（圖縮到 0.87 倍）時，所有文字實際 ≥ 約 14px：viewBox 內字級 ≥ 16；兩張圖同頁時樓梯圖樣 id 不重複", () => {
    const { container } = render(
      <>
        <FloorMap floor="2F" />
        <FloorMap floor="B1" />
      </>,
    );
    const sizes = [...container.querySelectorAll("svg text")].map((t) => Number(t.getAttribute("font-size")));
    expect(sizes.length).toBeGreaterThan(20);
    for (const size of sizes) expect(size).toBeGreaterThanOrEqual(16);
    const ids = [...container.querySelectorAll("pattern")].map((p) => p.id);
    expect(new Set(ids).size).toBe(2);
  });
});
