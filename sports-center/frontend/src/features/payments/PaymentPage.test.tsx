// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import type { ReactNode } from "react";
import { Link, MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import PaymentPage, { safeReturnTo } from "./PaymentPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const err = (code: string) => ({ error: { code, message: "x", details: {} } });
const PREVIEW = { source_type: "member_ticket", item_name: "10 次計次卡", amount: 1000 };

function setup(url = "/pay?source_type=member_ticket&target=5&return_to=/m/records", extra?: ReactNode) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[url]}>
        {extra}
        <PaymentPage />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

type PostCall = [string, { params: { header: Record<string, string> }; body: { outcome: string; target: number } }];

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
  vi.unstubAllGlobals();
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

  it("預約付款成功顯示「預約已確認」；逾期的預覽顯示「已超過繳費期限，無法付款」", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, { source_type: "reservation", item_name: "羽球場A 11/05 12:00–14:00", amount: 400 }) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { result: "paid", payment_id: 1, amount: 400, item_name: "羽球場A 11/05 12:00–14:00" }) as never);
    setup("/pay?source_type=reservation&target=9");
    fireEvent.click(await screen.findByRole("button", { name: "付款成功" }));
    expect(await screen.findByText("預約已確認")).toBeTruthy();
    cleanup();
    vi.mocked(api.GET).mockResolvedValue({ data: undefined, error: { error: { code: "PAYMENT_DEADLINE_PASSED", message: "x", details: {} } }, response: { status: 422 } } as never);
    setup("/pay?source_type=reservation&target=9");
    expect((await screen.findByRole("alert")).textContent).toContain("已超過繳費期限，無法付款");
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

  it("先失敗、再遇到 ALREADY_PAID：舊的「付款未完成」提示被清掉，只剩一個提示", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, PREVIEW) as never);
    vi.mocked(api.POST)
      .mockResolvedValueOnce(res(200, { result: "failed", payment_id: null, amount: 1000, item_name: "x" }) as never)
      .mockResolvedValueOnce(res(409, undefined, err("ALREADY_PAID")) as never);
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "付款失敗" }));
    expect((await screen.findByRole("alert")).textContent).toContain("付款未完成");
    fireEvent.click(screen.getByRole("button", { name: "付款成功" }));
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("這筆已經付款完成"));
    expect(screen.getAllByRole("alert")).toHaveLength(1);
    expect(screen.queryByText(/付款未完成/)).toBeNull();
  });

  it("同一次掛載中換 target：換新 key、清掉舊結果、重新取預覽", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, PREVIEW) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { result: "paid", payment_id: 1, amount: 1000, item_name: "x" }) as never);
    setup(
      "/pay?source_type=member_ticket&target=5",
      <Link to="/pay?source_type=member_ticket&target=6">換項目</Link>,
    );
    fireEvent.click(await screen.findByRole("button", { name: "付款成功" }));
    await screen.findByRole("status");
    fireEvent.click(screen.getByRole("link", { name: "換項目" }));
    // 舊的成功結果消失，回到付款表單
    const btn = await screen.findByRole("button", { name: "付款成功" });
    expect(screen.queryByRole("status")).toBeNull();
    const getCalls = vi.mocked(api.GET).mock.calls as unknown as [string, { params: { query: { target: number } } }][];
    expect(getCalls.map((c) => c[1].params.query.target)).toEqual([5, 6]);
    fireEvent.click(btn);
    await waitFor(() => expect(api.POST).toHaveBeenCalledTimes(2));
    const calls = vi.mocked(api.POST).mock.calls as unknown as PostCall[];
    expect(calls[0][1].body.target).toBe(5);
    expect(calls[1][1].body.target).toBe(6);
    expect(calls[1][1].params.header["Idempotency-Key"]).not.toBe(calls[0][1].params.header["Idempotency-Key"]);
  });

  it("沒有 crypto.randomUUID 時退回 getRandomValues，產生 UUID v4 格式的 key", async () => {
    vi.stubGlobal("crypto", {
      getRandomValues: (a: Uint8Array) => {
        a.fill(0xab);
        return a;
      },
    });
    vi.mocked(api.GET).mockResolvedValue(res(200, PREVIEW) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { result: "paid", payment_id: 1, amount: 1000, item_name: "x" }) as never);
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "付款成功" }));
    await waitFor(() => expect(api.POST).toHaveBeenCalledTimes(1));
    const calls = vi.mocked(api.POST).mock.calls as unknown as PostCall[];
    expect(calls[0][1].params.header["Idempotency-Key"]).toMatch(
      /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
    );
  });

  it("預覽遇到網路錯誤（非 ApiError）：顯示系統錯誤、不出現付款按鈕", async () => {
    vi.mocked(api.GET).mockRejectedValue(new TypeError("Failed to fetch"));
    setup();
    expect((await screen.findByRole("alert")).textContent).toContain("系統發生錯誤");
    expect(screen.queryByRole("button", { name: "付款成功" })).toBeNull();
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

describe("PaymentPage：報名名額被搶（Story 8.4）", () => {
  const SESSION = {
    id: 7, course_id: 1, course_name: "瑜珈入門", coach_id: 2, coach_name: "教練一", classroom_id: 3, classroom_name: "韻律教室",
    session_date: "2026-11-20", start_at: "2026-11-20T10:00:00+08:00", end_at: "2026-11-20T11:00:00+08:00", status: "open",
    remaining_seats: 0, amount_payable: 400, waitlist_open: true, my_waitlist_position: null, waitlist_cutoff_hours: 2,
  };

  function route(session: Record<string, unknown>) {
    vi.mocked(api.GET).mockImplementation((async (path: string) =>
      path === "/api/v1/sessions" ? res(200, [session]) : res(200, { source_type: "enrollment", item_name: "瑜珈入門", amount: 400 })) as never);
  }

  it("付款回 SESSION_FULL：顯示建議行與候補詢問，確認後成功並顯示候補順位", async () => {
    route(SESSION);
    vi.mocked(api.POST).mockImplementation((async (path: string) =>
      path === "/api/v1/payments" ? res(409, undefined, err("SESSION_FULL")) : res(200, { enrollment_id: 1, session_id: 7, status: "waitlisted", position: 1 })) as never);
    setup("/pay?source_type=enrollment&target=7&return_to=/m/courses");
    fireEvent.click(await screen.findByRole("button", { name: "付款成功" }));
    await waitFor(() => expect(screen.getByText(/這個場次已額滿/).textContent).toContain("您可以加入候補，候補不需先付款。"));
    fireEvent.click(await screen.findByRole("button", { name: /^加入候補 瑜珈入門/ }));
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "確認加入候補" }));
    await waitFor(() => expect(vi.mocked(api.POST).mock.calls.some((c) => c[0] === "/api/v1/sessions/{session_id}/waitlist")).toBe(true));
  });

  it("額滿且已不開放候補：顯示 WAITLIST_CLOSED 說明，沒有加入候補鈕", async () => {
    route({ ...SESSION, waitlist_open: false });
    vi.mocked(api.POST).mockResolvedValue(res(409, undefined, err("SESSION_FULL")) as never);
    setup("/pay?source_type=enrollment&target=7&return_to=/m/courses");
    fireEvent.click(await screen.findByRole("button", { name: "付款成功" }));
    expect(await screen.findByText(/距開始 2 小時以內，已額滿且不開放候補/)).toBeTruthy();
    expect(screen.queryByRole("button", { name: /^加入候補/ })).toBeNull();
    expect(screen.queryByText(/您可以加入候補/)).toBeNull(); // 不可候補時不附建議行，避免與說明矛盾
  });

  it("預覽 GET 直接回 SESSION_FULL：訊息含候補建議行，並出現加入候補鈕", async () => {
    vi.mocked(api.GET).mockImplementation((async (path: string) =>
      path === "/api/v1/sessions" ? res(200, [SESSION]) : res(409, undefined, err("SESSION_FULL"))) as never);
    setup("/pay?source_type=enrollment&target=7&return_to=/m/courses");
    await waitFor(() => expect(screen.getByRole("alert").textContent).toContain("您可以加入候補，候補不需先付款。"));
    expect(await screen.findByRole("button", { name: /^加入候補 瑜珈入門/ })).toBeTruthy();
  });

  it("加入候補成功後重取清單帶候補順位：只留「候補順位 1」，不再顯示額滿錯誤", async () => {
    let listCalls = 0;
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path !== "/api/v1/sessions") return res(409, undefined, err("SESSION_FULL"));
      listCalls += 1;
      return res(200, [listCalls === 1 ? SESSION : { ...SESSION, waitlist_open: false, my_waitlist_position: 1 }]);
    }) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { enrollment_id: 1, session_id: 7, status: "waitlisted", position: 1 }) as never);
    setup("/pay?source_type=enrollment&target=7&return_to=/m/courses");
    fireEvent.click(await screen.findByRole("button", { name: /^加入候補 瑜珈入門/ }));
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "確認加入候補" }));
    expect(await screen.findByText("候補順位 1")).toBeTruthy();
    await waitFor(() => expect(screen.queryByText(/這個場次已額滿/)).toBeNull());
    expect(screen.queryByText(/您可以加入候補/)).toBeNull();
  });

  it("已加入候補後：付款成功／失敗鈕停用，避免再按得到看不見的 ALREADY_ENROLLED", async () => {
    route({ ...SESSION, waitlist_open: false, my_waitlist_position: 1 });
    vi.mocked(api.POST).mockResolvedValue(res(409, undefined, err("SESSION_FULL")) as never);
    setup("/pay?source_type=enrollment&target=7&return_to=/m/courses");
    fireEvent.click(await screen.findByRole("button", { name: "付款成功" }));
    expect(await screen.findByText("候補順位 1")).toBeTruthy();
    await waitFor(() => expect((screen.getByRole("button", { name: "付款成功" }) as HTMLButtonElement).disabled).toBe(true));
    expect((screen.getByRole("button", { name: "付款失敗" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("以 enrollment_id 付款（遞補後待繳費，Story 8.9）：預覽與付款都帶 enrollment_id；失敗建議行為「報名仍保留」", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(200, { source_type: "enrollment", item_name: "瑜珈入門", amount: 400 }) as never);
    vi.mocked(api.POST).mockResolvedValue(res(200, { result: "failed", payment_id: null, amount: 400, item_name: "瑜珈入門" }) as never);
    setup("/pay?source_type=enrollment&enrollment_id=12&return_to=/m/records?tab=courses");
    expect(await screen.findByText("瑜珈入門")).toBeTruthy();
    expect(vi.mocked(api.GET).mock.calls[0][1]).toEqual({ params: { query: { source_type: "enrollment", enrollment_id: 12 } } });
    fireEvent.click(screen.getByRole("button", { name: "付款失敗" }));
    expect((await screen.findByRole("alert")).textContent).toContain("報名仍保留，請在繳費期限前再次付款。");
    const body = (vi.mocked(api.POST).mock.calls[0][1] as { body: Record<string, unknown> }).body;
    expect(body).toEqual({ source_type: "enrollment", enrollment_id: 12, outcome: "failure" });
  });

  it("課程待繳費逾期（PAYMENT_DEADLINE_PASSED）：建議行不是「請重新預約」", async () => {
    vi.mocked(api.GET).mockResolvedValue(res(422, undefined, err("PAYMENT_DEADLINE_PASSED")) as never);
    setup("/pay?source_type=enrollment&enrollment_id=12");
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("名額已釋出，請回課程頁重新報名或加入候補。");
    expect(alert.textContent).not.toContain("重新預約");
  });

  it("enrollment_id 與 target 同時出現、或非課程來源帶 enrollment_id：視為資料不完整", async () => {
    setup("/pay?source_type=enrollment&enrollment_id=12&target=7");
    expect(await screen.findByText("付款資訊不完整，請從原本的頁面重新進入")).toBeTruthy();
    cleanup();
    setup("/pay?source_type=reservation&enrollment_id=12");
    expect(await screen.findByText("付款資訊不完整，請從原本的頁面重新進入")).toBeTruthy();
    cleanup();
    setup("/pay?source_type=enrollment&enrollment_id=abc&target=7"); // 格式不合不可悄悄退回 target 路徑
    expect(await screen.findByText("付款資訊不完整，請從原本的頁面重新進入")).toBeTruthy();
  });
});
