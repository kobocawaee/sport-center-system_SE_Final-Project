// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import PaymentPage, { safeReturnTo } from "./PaymentPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const err = (code: string) => ({ error: { code, message: "x", details: {} } });
const PREVIEW = { source_type: "member_ticket", item_name: "10 次計次卡", amount: 1000 };

function setup(url = "/pay?source_type=member_ticket&target=5&return_to=/m/records") {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>
        <PaymentPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("PaymentPage", () => {
  it("顯示來源類型、項目、實付金額與兩個按鈕", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, PREVIEW) as never);
    setup();
    expect(await screen.findByText("10 次計次卡")).toBeTruthy();
    expect(screen.getByText("票券")).toBeTruthy();
    expect(screen.getByText("NT$ 1,000")).toBeTruthy();
    expect(screen.getByRole("button", { name: "付款成功" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "付款失敗" })).toBeTruthy();
  });

  it("連點「付款成功」3 次只送出 1 個請求；送出中兩鈕停用並顯示處理中", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, PREVIEW) as never);
    let resolve!: (v: unknown) => void;
    vi.mocked(api.POST).mockReturnValue(new Promise((r) => (resolve = r)) as never);
    setup();
    const btn = await screen.findByRole("button", { name: "付款成功" });
    fireEvent.click(btn);
    fireEvent.click(btn);
    fireEvent.click(btn);
    expect(api.POST).toHaveBeenCalledTimes(1);
    const busy = await screen.findAllByRole("button", { name: "處理中…" });
    expect(busy).toHaveLength(2);
    expect(busy.every((b) => (b as HTMLButtonElement).disabled)).toBe(true);
    resolve(res(200, { result: "paid", payment_id: 9, amount: 1000, item_name: "10 次計次卡" }));
    expect(await screen.findByText("付款成功")).toBeTruthy();
  });

  it("成功顯示結果與站內返回連結", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, PREVIEW) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { result: "paid", payment_id: 9, amount: 1000, item_name: "10 次計次卡" }) as never);
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "付款成功" }));
    expect(await screen.findByRole("status")).toBeTruthy();
    expect(screen.getByRole("link", { name: "返回" }).getAttribute("href")).toBe("/m/records");
  });

  it("失敗留在頁面、顯示依來源的文案；再按「付款成功」沿用同一個 key", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, PREVIEW) as never);
    vi.mocked(api.POST)
      .mockResolvedValueOnce(res(200, { result: "failed", payment_id: null, amount: 1000, item_name: "x" }) as never)
      .mockResolvedValueOnce(res(200, { result: "paid", payment_id: 1, amount: 1000, item_name: "x" }) as never);
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "付款失敗" }));
    expect((await screen.findByRole("alert")).textContent).toBe("付款未完成，沒有扣款。您可以重新購買。");
    fireEvent.click(screen.getByRole("button", { name: "付款成功" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledTimes(2));
    const calls = vi.mocked(api.POST).mock.calls as unknown as [string, { params: { header: Record<string, string> }; body: { outcome: string } }][];
    expect(calls[0][1].body.outcome).toBe("failure");
    expect(calls[1][1].body.outcome).toBe("success");
    const k = calls[0][1].params.header["Idempotency-Key"];
    expect(k).toBeTruthy();
    expect(calls[1][1].params.header["Idempotency-Key"]).toBe(k);
  });

  it("ALREADY_PAID 依 code 顯示訊息與建議，按鈕恢復可用", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, PREVIEW) as never);
    vi.mocked(api.POST).mockResolvedValue(res(409, undefined, err("ALREADY_PAID")) as never);
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "付款成功" }));
    expect((await screen.findByRole("alert")).textContent).toContain("這筆已經付款完成，不需重複付款");
    expect(screen.getByRole("alert").textContent).toContain("請到「我的紀錄」查看狀態");
    expect((screen.getByRole("button", { name: "付款成功" }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("參數不合法：不呼叫 API，顯示提示", () => {
    setup("/pay?source_type=bogus&target=abc");
    expect(screen.getByRole("alert").textContent).toContain("付款資訊不完整");
    expect(api.GET).not.toHaveBeenCalled();
  });

  it("預覽 404：顯示錯誤、沒有付款按鈕", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(404, undefined, err("NOT_FOUND")) as never);
    setup();
    expect((await screen.findByRole("alert")).textContent).toContain("找不到");
    expect(screen.queryByRole("button", { name: "付款成功" })).toBeNull();
  });

  it("return_to 不安全時不顯示返回連結", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, PREVIEW) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { result: "paid", payment_id: 1, amount: 1000, item_name: "x" }) as never);
    setup("/pay?source_type=member_ticket&target=5&return_to=//evil.com");
    fireEvent.click(await screen.findByRole("button", { name: "付款成功" }));
    await screen.findByRole("status");
    expect(screen.queryByRole("link")).toBeNull();
  });
});

describe("safeReturnTo", () => {
  it("只接受站內相對路徑", () => {
    expect(safeReturnTo("/m/records")).toBe("/m/records");
    for (const bad of [null, "", "//evil.com", "/\\evil.com", "https://evil.com", "/\t/evil.com", "/\n/evil.com", "m/records", "javascript:alert(1)"]) {
      expect(safeReturnTo(bad)).toBeNull();
    }
  });
});
