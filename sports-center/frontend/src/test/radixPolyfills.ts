// jsdom 缺少 Radix（Select、AlertDialog）會用到的瀏覽器 API；由 vite.config.ts 的 test.setupFiles 載入。
// 非 jsdom 的測試檔（node 環境）沒有 Element，直接略過。
if (typeof Element !== "undefined") {
  class ResizeObserverStub {
    observe() {}
    unobserve() {}
    disconnect() {}
  }
  globalThis.ResizeObserver ??= ResizeObserverStub as unknown as typeof ResizeObserver;
  Element.prototype.hasPointerCapture ??= () => false;
  Element.prototype.setPointerCapture ??= () => {};
  Element.prototype.releasePointerCapture ??= () => {};
  Element.prototype.scrollIntoView ??= () => {};
}
