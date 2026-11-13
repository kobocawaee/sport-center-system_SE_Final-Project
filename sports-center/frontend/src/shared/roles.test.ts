import { describe, expect, it } from "vitest";
import { ROLE_LABELS, STAFF_ROLES, roleLabel } from "./roles";

describe("角色字典", () => {
  it("四個角色的中文名稱", () => {
    expect(ROLE_LABELS).toEqual({
      front_desk: "工作人員",
      coach: "教練",
      ops_manager: "營運主管",
      sys_admin: "系統管理員",
    });
    expect(STAFF_ROLES).toEqual(["front_desk", "coach", "ops_manager", "sys_admin"]);
  });
  it("未知或空值不崩潰", () => {
    expect(roleLabel("waiter")).toBe("waiter");
    expect(roleLabel(null)).toBe("");
  });
});
