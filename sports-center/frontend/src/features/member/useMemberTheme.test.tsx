// @vitest-environment jsdom
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { useMemberTheme } from "./useMemberTheme";

function Probe() {
  useMemberTheme();
  return null;
}

const theme = () => document.documentElement.getAttribute("data-theme");

afterEach(() => {
  cleanup();
  document.documentElement.removeAttribute("data-theme");
});

describe("useMemberTheme", () => {
  it("掛載時把 data-theme=member 設在 <html>（Portal 才吃得到），卸載後還原為沒有", () => {
    expect(theme()).toBeNull();
    const { unmount } = render(<Probe />);
    expect(theme()).toBe("member");
    unmount();
    expect(theme()).toBeNull();
  });

  it("卸載時還原成原本的值", () => {
    document.documentElement.setAttribute("data-theme", "staff");
    const { unmount } = render(<Probe />);
    expect(theme()).toBe("member");
    unmount();
    expect(theme()).toBe("staff");
  });
});
