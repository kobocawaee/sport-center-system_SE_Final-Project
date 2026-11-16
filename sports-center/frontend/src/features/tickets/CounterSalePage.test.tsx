// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import CounterSalePage from "./CounterSalePage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));
vi.mock("../auth/AuthProvider", () => ({ useAuth: () => ({ logout: vi.fn().mockResolvedValue(undefined) }) }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const err = (code: string) => ({ error: { code, message: "m" } });
const type = (id: number, over: object = {}) => ({
  id, name: `票種${id}`, venue_id: 1, venue_name: "健身房", kind: "punch_card", uses: 10, valid_days: 90,
  price: 1000, status: "active", created_at: "2026-11-01T00:00:00+08:00", ...over,
});
const quote = (id: number, amount: number) => ({
  member_no: "M000001", member_name: "王小明", member_category: "senior", ticket_type_id: id, item_name: `票種${id}`, amount,
});

function mockGet(types: unknown[], quotes: Record<number, number | string>) {
  vi.mocked(api.GET).mockImplementation((async (path: string, opts?: { params?: { query?: { ticket_type_id?: number } } }) => {
    if (path === "/api/v1/ticket-types") return res(200, types);
    const id = opts!.params!.query!.ticket_type_id!;
    const q = quotes[id];
    return typeof q === "number" ? res(200, quote(id, q)) : res(q === "NOT_FOUND" ? 404 : 422, undefined, err(q));
  }) as never);
}

function setup(url = "/s/tickets") {
  render(
    <MemoryRouter initialEntries={[url]}>
      <Routes>
        <Route path="/s/tickets" element={<CounterSalePage />} />
        <Route path="/s/members" element={<p>會員查詢頁</p>} />
      </Routes>
    </MemoryRouter>,
  );
}
const lookup = (no = "M000001") => {
  fireEvent.change(screen.getByLabelText("會員編號"), { target: { value: no } });
  fireEvent.click(screen.getByRole("button", { name: "查詢" }));
};

afterEach(() => { cleanup(); vi.resetAllMocks(); });

describe("CounterSalePage", () => {
  it("查詢後顯示會員姓名、身分別與各票種折後金額；選票種後按鈕帶金額", async () => {
    mockGet([type(1), type(2, { price: 900 })], { 1: 500, 2: 900 });
    setup();
    lookup();
    expect(await screen.findByText(/王小明（M000001）/)).toBeTruthy();
    expect(screen.getByText(/身分別：長者/)).toBeTruthy();
    expect(screen.getByText("NT$ 500").textContent).toBe("折後金額 NT$ 500");
    expect(screen.getByText("NT$ 1,000").textContent).toBe("原價 NT$ 1,000");
    expect((screen.getByRole("button", { name: "確認收款" }) as HTMLButtonElement).disabled).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: /票種1/ }));
    expect(screen.getByRole("button", { name: "確認收款 NT$ 500" })).toBeTruthy();
  });

  it("找不到會員：標題「查無可用的會員」、建議行「請先代為註冊」並連到代註冊", async () => {
    mockGet([type(1)], { 1: "NOT_FOUND" });
    setup();
    lookup("M999999");
    const panel = await screen.findByTestId("sale-result-deny");
    expect(panel.querySelector("p")?.textContent).toBe("查無可用的會員");
    expect(screen.getByText("請先代為註冊")).toBeTruthy();
    fireEvent.click(screen.getByRole("link", { name: "前往代註冊" }));
    expect(await screen.findByText("會員查詢頁")).toBeTruthy();
  });

  it("沒有上架票種：顯示提示", async () => {
    mockGet([], {});
    setup();
    lookup();
    expect((await screen.findByTestId("sale-result-deny")).textContent).toBe("目前沒有上架的票券");
  });

  it("確認收款：帶會員編號、票種與 Idempotency-Key，成功顯示已收款並清空", async () => {
    mockGet([type(1)], { 1: 500 });
    vi.mocked(api.POST).mockResolvedValue(res(200, { payment_id: 9, member_no: "M000001", member_name: "王小明", item_name: "票種1", amount: 500 }) as never);
    setup();
    lookup();
    fireEvent.click(await screen.findByRole("radio", { name: /票種1/ }));
    fireEvent.click(screen.getByRole("button", { name: "確認收款 NT$ 500" }));
    expect(await screen.findByText("已收款 NT$ 500")).toBeTruthy();
    const [path, opts] = vi.mocked(api.POST).mock.calls[0] as [string, { params: { header: Record<string, string> }; body: unknown }];
    expect(path).toBe("/api/v1/counter/tickets");
    expect(opts.body).toEqual({ member_no: "M000001", ticket_type_id: 1 });
    expect(opts.params.header["Idempotency-Key"]).toMatch(/\S{8,}/);
    expect(screen.queryByRole("radio")).toBeNull();
    expect((screen.getByLabelText("會員編號") as HTMLInputElement).value).toBe("");
  });

  it("網路失敗：顯示連線失敗，重送沿用同一個 key", async () => {
    mockGet([type(1)], { 1: 500 });
    vi.mocked(api.POST).mockRejectedValueOnce(new TypeError("fetch failed")).mockResolvedValueOnce(
      res(200, { payment_id: 9, member_no: "M000001", member_name: "王小明", item_name: "票種1", amount: 500 }) as never,
    );
    setup();
    lookup();
    fireEvent.click(await screen.findByRole("radio", { name: /票種1/ }));
    fireEvent.click(screen.getByRole("button", { name: "確認收款 NT$ 500" }));
    expect(await screen.findByText("連線失敗，尚未確認是否已完成")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "重送" }));
    expect(await screen.findByText("已收款 NT$ 500")).toBeTruthy();
    const keys = vi.mocked(api.POST).mock.calls.map((c) => (c[1] as { params: { header: Record<string, string> } }).params.header["Idempotency-Key"]);
    expect(keys).toHaveLength(2);
    expect(keys[0]).toBe(keys[1]);
  });

  // ---- 冪等鍵：綁（會員，票種），成功後才換新 ----
  const sold = (n = 500) => res(200, { payment_id: 9, member_no: "M000001", member_name: "王小明", item_name: "票種1", amount: n }) as never;
  const postKeys = () =>
    vi.mocked(api.POST).mock.calls.map((c) => (c[1] as { params: { header: Record<string, string> } }).params.header["Idempotency-Key"]);
  const pick = async (name: RegExp, amount: number) => {
    fireEvent.click(await screen.findByRole("radio", { name }));
    fireEvent.click(screen.getByRole("button", { name: `確認收款 NT$ ${amount}` }));
  };

  it("網路失敗後重新查詢、再選同一票種：沿用同一個 key（第一次可能已入帳）", async () => {
    mockGet([type(1)], { 1: 500 });
    vi.mocked(api.POST).mockRejectedValueOnce(new TypeError("fetch failed")).mockResolvedValueOnce(sold());
    setup();
    lookup();
    await pick(/票種1/, 500);
    expect(await screen.findByText("連線失敗，尚未確認是否已完成")).toBeTruthy();
    lookup();
    await pick(/票種1/, 500);
    expect(await screen.findByText("已收款 NT$ 500")).toBeTruthy();
    const keys = postKeys();
    expect(keys).toHaveLength(2);
    expect(keys[0]).toBe(keys[1]);
  });

  it("成功後再賣一張：換新的 key", async () => {
    mockGet([type(1)], { 1: 500 });
    vi.mocked(api.POST).mockResolvedValue(sold());
    setup();
    lookup();
    await pick(/票種1/, 500);
    expect(await screen.findByText("已收款 NT$ 500")).toBeTruthy();
    lookup();
    await pick(/票種1/, 500);
    await waitFor(() => expect(vi.mocked(api.POST)).toHaveBeenCalledTimes(2));
    const keys = postKeys();
    expect(keys[0]).not.toBe(keys[1]);
  });

  it("換票種：換新的 key，換回原票種沿用原 key", async () => {
    mockGet([type(1), type(2)], { 1: 500, 2: 500 });
    vi.mocked(api.POST).mockRejectedValue(new TypeError("fetch failed"));
    setup();
    lookup();
    await pick(/票種1/, 500);
    await screen.findByText("連線失敗，尚未確認是否已完成");
    await pick(/票種2/, 500);
    await waitFor(() => expect(vi.mocked(api.POST)).toHaveBeenCalledTimes(2));
    await screen.findByText("連線失敗，尚未確認是否已完成");
    await pick(/票種1/, 500);
    await waitFor(() => expect(vi.mocked(api.POST)).toHaveBeenCalledTimes(3));
    const keys = postKeys();
    expect(keys[0]).not.toBe(keys[1]);
    expect(keys[2]).toBe(keys[0]);
  });

  it("下架票種（422）：顯示原因與建議，不清空", async () => {
    mockGet([type(1)], { 1: 500 });
    vi.mocked(api.POST).mockResolvedValue(res(422, undefined, err("TICKET_TYPE_UNAVAILABLE")) as never);
    setup();
    lookup();
    fireEvent.click(await screen.findByRole("radio", { name: /票種1/ }));
    fireEvent.click(screen.getByRole("button", { name: "確認收款 NT$ 500" }));
    expect((await screen.findByTestId("sale-result-deny")).textContent).toContain("此票券已下架，無法購買");
    expect(screen.getByRole("radio", { name: /票種1/ })).toBeTruthy();
  });

  it("場地維修中／停用（422 TICKET_VENUE_UNAVAILABLE）：顯示中文原因與建議，不清空", async () => {
    mockGet([type(1)], { 1: 500 });
    vi.mocked(api.POST).mockResolvedValue(res(422, undefined, err("TICKET_VENUE_UNAVAILABLE")) as never);
    setup();
    lookup();
    fireEvent.click(await screen.findByRole("radio", { name: /票種1/ }));
    fireEvent.click(screen.getByRole("button", { name: "確認收款 NT$ 500" }));
    const deny = (await screen.findByTestId("sale-result-deny")).textContent;
    expect(deny).toContain("此場地目前不開放，無法購買票券");
    expect(deny).toContain("請改選其他場地的票券，或待場地恢復開放後再購買。");
    expect(screen.getByRole("radio", { name: /票種1/ })).toBeTruthy();
  });

  it("網址帶 member_no：進頁自動查詢並預填", async () => {
    mockGet([type(1)], { 1: 500 });
    setup("/s/tickets?member_no=M000001");
    expect(await screen.findByText(/王小明（M000001）/)).toBeTruthy();
    expect((screen.getByLabelText("會員編號") as HTMLInputElement).value).toBe("M000001");
    await waitFor(() => expect(vi.mocked(api.GET)).toHaveBeenCalledTimes(2));
  });

  it("空白會員編號：行內錯誤、不送出", () => {
    setup();
    fireEvent.click(screen.getByRole("button", { name: "查詢" }));
    expect(screen.getByText("請輸入會員編號")).toBeTruthy();
    expect(api.GET).not.toHaveBeenCalled();
  });
});
