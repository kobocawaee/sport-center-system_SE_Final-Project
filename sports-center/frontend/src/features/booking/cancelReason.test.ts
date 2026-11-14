import { describe, expect, it } from "vitest"
import { cancelledLabel } from "./cancelReason"

describe("cancelledLabel", () => {
  it("逾時未繳費", () => {
    expect(cancelledLabel("payment_timeout")).toBe("已取消（逾時未繳費）")
  })
  it("未知或空原因只顯示已取消", () => {
    expect(cancelledLabel("other")).toBe("已取消")
    expect(cancelledLabel(null)).toBe("已取消")
  })
  it("Object 原型上的鍵名不被當成原因", () => {
    expect(cancelledLabel("toString")).toBe("已取消")
    expect(cancelledLabel("constructor")).toBe("已取消")
  })
})
