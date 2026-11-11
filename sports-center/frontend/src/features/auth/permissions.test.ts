import { describe, expect, it } from "vitest";
import { can, type Me } from "./permissions";

const me: Me = { kind: "staff", id: 1, role: "sys_admin", permissions: ["manage_venue"] };

describe("can", () => {
  it("有權限鍵才為真", () => {
    expect(can(me, "manage_venue")).toBe(true);
    expect(can(me, "manage_staff")).toBe(false);
  });
  it("未登入一律為假", () => {
    expect(can(null, "manage_venue")).toBe(false);
    expect(can(undefined, "manage_venue")).toBe(false);
  });
});
