// @vitest-environment jsdom
import { act, cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { useWideLayout } from "./useWideLayout";

function Probe() {
  return <p>{useWideLayout() ? "wide" : "narrow"}</p>;
}

const original = window.matchMedia;
afterEach(() => { cleanup(); window.matchMedia = original; });

describe("useWideLayout", () => {
  it("addEventListener：掛載後 change 事件讓版面在單欄與雙欄間切換，卸載時取消訂閱", () => {
    let cur = false;
    const listeners = new Set<() => void>();
    const remove = vi.fn((_: string, f: () => void) => listeners.delete(f));
    window.matchMedia = (() => ({
      get matches() { return cur; },
      addEventListener: (_: string, f: () => void) => listeners.add(f),
      removeEventListener: remove,
    })) as never;
    const { unmount } = render(<Probe />);
    expect(screen.getByText("narrow")).toBeTruthy();
    expect(listeners.size).toBe(1);
    cur = true;
    act(() => listeners.forEach((f) => f()));
    expect(screen.getByText("wide")).toBeTruthy();
    cur = false;
    act(() => listeners.forEach((f) => f()));
    expect(screen.getByText("narrow")).toBeTruthy();
    unmount();
    expect(remove).toHaveBeenCalledTimes(1);
    expect(listeners.size).toBe(0);
  });

  it("舊瀏覽器只有 addListener／removeListener 也能切換並取消訂閱", () => {
    let cur = false;
    const listeners = new Set<() => void>();
    const remove = vi.fn((f: () => void) => listeners.delete(f));
    window.matchMedia = (() => ({
      get matches() { return cur; },
      addListener: (f: () => void) => listeners.add(f),
      removeListener: remove,
    })) as never;
    const { unmount } = render(<Probe />);
    cur = true;
    act(() => listeners.forEach((f) => f()));
    expect(screen.getByText("wide")).toBeTruthy();
    unmount();
    expect(remove).toHaveBeenCalledTimes(1);
  });

  it("沒有 matchMedia：視為單欄、不報錯", () => {
    window.matchMedia = undefined as never;
    render(<Probe />);
    expect(screen.getByText("narrow")).toBeTruthy();
  });
});
