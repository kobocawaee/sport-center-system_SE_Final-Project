// @vitest-environment jsdom
import { cleanup, render } from "@testing-library/react";
import jsQR from "jsqr";
import { afterEach, describe, expect, it } from "vitest";
import MemberQr from "./MemberQr";

afterEach(cleanup);

/** 把渲染出的 SVG（每個深色模組一個 rect）轉成像素後以 jsQR 解碼，驗證「掃到的內容」。 */
function decodeSvg(svg: SVGSVGElement): string | null {
  const [, , w] = svg.getAttribute("viewBox")!.split(" ").map(Number);
  const scale = 8;
  const px = w * scale;
  const data = new Uint8ClampedArray(px * px * 4).fill(255); // 白底
  for (const r of Array.from(svg.querySelectorAll("rect"))) {
    if (r.getAttribute("fill") !== "#0f172a") continue;
    const x0 = Number(r.getAttribute("x")) * scale;
    const y0 = Number(r.getAttribute("y")) * scale;
    for (let y = y0; y < y0 + scale; y++) {
      for (let x = x0; x < x0 + scale; x++) {
        const i = (y * px + x) * 4;
        data[i] = data[i + 1] = data[i + 2] = 15;
      }
    }
  }
  return jsQR(data, px, px)?.data ?? null;
}

describe("MemberQr", () => {
  it.each(["M000388", "M000001", "M999999"])("解碼內容恰為 member_no：%s", (no) => {
    const { getByRole } = render(<MemberQr value={no} />);
    expect(decodeSvg(getByRole("img", { name: "會員 QR 碼" }) as unknown as SVGSVGElement)).toBe(no);
  });
});
