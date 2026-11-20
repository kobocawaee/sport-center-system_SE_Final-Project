import { describe, expect, it } from "vitest";
import { landingPath } from "./landing";

describe("landingPath", () => {
  it("有 manage_staff 的員工 → 員工帳號頁，其餘員工與會員維持 /", () => {
    expect(landingPath({ kind: "staff", id: 1, role: "sys_admin", permissions: ["manage_staff"] })).toBe("/s/staff");
    for (const role of ["front_desk", "ops_manager"]) {
      expect(landingPath({ kind: "staff", id: 1, role, permissions: [] })).toBe("/");
    }
    expect(landingPath({ kind: "member", id: 1, role: null, permissions: [] })).toBe("/");
  });

  it("有 view_own_schedule 的員工（教練）→ 我的課表；沒有該鍵的教練維持 /；會員不導向", () => {
    expect(landingPath({ kind: "staff", id: 1, role: "coach", permissions: ["view_own_schedule", "view_roster"] })).toBe("/s/schedule");
    expect(landingPath({ kind: "staff", id: 1, role: "coach", permissions: [] })).toBe("/");
    expect(landingPath({ kind: "member", id: 1, role: null, permissions: ["view_own_schedule"] })).toBe("/");
  });

  it("只看權限鍵、不看角色：sys_admin 但沒有 manage_staff → /；其他角色有 manage_staff → /s/staff", () => {
    expect(landingPath({ kind: "staff", id: 1, role: "sys_admin", permissions: [] })).toBe("/");
    expect(landingPath({ kind: "staff", id: 1, role: "coach", permissions: ["manage_staff"] })).toBe("/s/staff");
  });

  it("會員即使帶有 manage_staff 也不導向員工頁", () => {
    expect(landingPath({ kind: "member", id: 1, role: null, permissions: ["manage_staff"] })).toBe("/");
  });

  it("有 view_dashboard 的員工（營運主管）→ 營運儀表板；沒有該鍵的 ops_manager 與 front_desk 維持 /；會員不導向", () => {
    expect(landingPath({ kind: "staff", id: 1, role: "ops_manager", permissions: ["view_dashboard", "manage_price"] })).toBe("/s/dashboard");
    expect(landingPath({ kind: "staff", id: 1, role: "ops_manager", permissions: ["manage_price"] })).toBe("/");
    expect(landingPath({ kind: "staff", id: 1, role: "front_desk", permissions: ["entry_scan", "maintain_member"] })).toBe("/");
    expect(landingPath({ kind: "member", id: 1, role: null, permissions: ["view_dashboard"] })).toBe("/");
  });

  it("只看權限鍵、不看角色；既有的 manage_staff、view_own_schedule 優先序不變", () => {
    expect(landingPath({ kind: "staff", id: 1, role: "coach", permissions: ["view_dashboard"] })).toBe("/s/dashboard");
    expect(landingPath({ kind: "staff", id: 1, role: "sys_admin", permissions: ["manage_staff", "view_dashboard"] })).toBe("/s/staff");
    expect(landingPath({ kind: "staff", id: 1, role: "coach", permissions: ["view_own_schedule", "view_dashboard"] })).toBe("/s/schedule");
  });
});
