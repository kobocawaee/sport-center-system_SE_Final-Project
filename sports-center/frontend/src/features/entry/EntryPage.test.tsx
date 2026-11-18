// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import EntryPage from "./EntryPage";
import { SERVICE_VENUE_KEY, loadServiceVenue, saveServiceVenue } from "./serviceVenue";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));
vi.mock("../auth/AuthProvider", () => ({ useAuth: () => ({ logout: vi.fn().mockResolvedValue(undefined) }) }));

const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });
const venue = (id: number, name: string) => ({ id, name, venue_type: name, usage_mode: "entry", capacity: 60, open_time: "08:00", close_time: "22:00", status: "open" });
const ok = (over: object = {}) => res(201, {
  entry_id: 1, member_no: "M000001", member_name: "王小明", venue_id: 1, venue_name: "健身房", entry_at: "2026-11-05T10:00:00+08:00",
  occupancy: 42, capacity: 60,
  ticket: { id: 9, kind: "punch_card", remaining_uses: 2, end_date: "2026-12-01" }, ...over,
});

let venues: unknown = res(200, [venue(1, "健身房"), venue(2, "泳池")]);
let scan: () => unknown = () => ok();

function setup() {
  vi.mocked(api.GET).mockImplementation((async () => venues) as never);
  vi.mocked(api.POST).mockImplementation((async () => scan()) as never);
  render(
    <MemoryRouter initialEntries={["/s/entry"]}>
      <Routes>
        <Route path="/s/entry" element={<EntryPage />} />
        <Route path="/s/tickets" element={<p>售票頁</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

const input = () => screen.getByLabelText("會員編號") as HTMLInputElement;
const select = async (id: string) => {
  await screen.findByRole("option", { name: "健身房" });
  fireEvent.change(screen.getByLabelText("目前服務場地"), { target: { value: id } });
};
const submit = (no = "M000001") => {
  fireEvent.change(input(), { target: { value: no } });
  fireEvent.submit(screen.getByRole("search"));
};

beforeEach(() => window.localStorage.clear());
afterEach(() => {
  cleanup();
  vi.resetAllMocks();
  venues = res(200, [venue(1, "健身房"), venue(2, "泳池")]);
  scan = () => ok();
});

describe("EntryPage", () => {
  it("只列入場制場地（以 usage_mode=entry 查詢）；未選場地時輸入欄與送出鈕停用", async () => {
    setup();
    await screen.findByRole("option", { name: "泳池" });
    expect(vi.mocked(api.GET).mock.calls[0][1]).toMatchObject({ params: { query: { usage_mode: "entry" } } });
    expect(input().disabled).toBe(true);
    expect((screen.getByRole("button", { name: "入場" }) as HTMLButtonElement).disabled).toBe(true);
  });

  it("場地清單只載入一次（不因重新 render 重複請求）", async () => {
    setup();
    await select("1");
    submit();
    await screen.findByTestId("scan-result-allow");
    expect(api.GET).toHaveBeenCalledTimes(1);
  });

  it("選場地後記住選擇、輸入欄啟用並聚焦；重新進頁還原選擇", async () => {
    setup();
    await select("2");
    expect(window.localStorage.getItem(SERVICE_VENUE_KEY)).toBe("2");
    expect(input().disabled).toBe(false);
    await waitFor(() => expect(document.activeElement).toBe(input()));
    cleanup();
    setup();
    await waitFor(() => expect((screen.getByLabelText("目前服務場地") as HTMLSelectElement).value).toBe("2"));
  });

  it("記住的場地已不在清單時視為未選", async () => {
    saveServiceVenue(99);
    setup();
    await screen.findByRole("option", { name: "泳池" });
    expect((screen.getByLabelText("目前服務場地") as HTMLSelectElement).value).toBe("");
    expect(input().disabled).toBe(true);
  });

  it("localStorage 讀寫丟例外時不崩潰", async () => {
    const spy = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => { throw new Error("blocked"); });
    const set = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => { throw new Error("blocked"); });
    expect(loadServiceVenue()).toBeNull();
    setup();
    await select("1");
    expect(input().disabled).toBe(false);
    spy.mockRestore();
    set.mockRestore();
  });

  it("會員編號格式不符不送出並顯示行內錯誤", async () => {
    setup();
    await select("1");
    submit("abc");
    expect(screen.getByText("會員編號格式為 M 加 6 位數字")).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("成功：綠色「允許入場」顯示會員、票券與剩餘次數；小寫與空白會被正規化；輸入欄清空", async () => {
    setup();
    await select("1");
    submit(" m000001 ");
    expect((await screen.findByTestId("scan-result-allow")).textContent).toContain("允許入場");
    expect(screen.getByTestId("scan-result-allow").textContent).toContain("王小明（M000001）健身房");
    expect(screen.getByTestId("scan-result-allow").textContent).toContain("計次卡｜剩餘次數 2 次｜到期日 2026-12-01");
    expect(vi.mocked(api.POST).mock.calls[0][1]).toMatchObject({ params: { path: { venue_id: 1 } }, body: { member_no: "M000001" } });
    expect(input().value).toBe("");
  });

  it("成功：結果面板顯示入場後的「目前 N／M」", async () => {
    setup();
    await select("1");
    submit();
    expect((await screen.findByTestId("scan-result-allow")).textContent).toContain("目前 42／60");
  });

  it("VENUE_FULL：紅色主文帶目前人數，建議行請會員稍候，且不顯示票券資訊", async () => {
    scan = () => fail(409, "VENUE_FULL", { current: 60, capacity: 60 });
    setup();
    await select("1");
    submit();
    const panel = await screen.findByTestId("scan-result-deny");
    expect(panel.textContent).toContain("人數已滿（目前 60／60）");
    expect(panel.textContent).toContain("請會員稍候，有人離場後再刷卡入場。");
    expect(screen.queryByTestId("scan-result-allow")).toBeNull();
  });

  it("VENUE_FULL：details 缺人數時只顯示「人數已滿」，不顯示 undefined 或 NaN", async () => {
    scan = () => fail(409, "VENUE_FULL", {});
    setup();
    await select("1");
    submit();
    const panel = await screen.findByTestId("scan-result-deny");
    expect(panel.textContent).toContain("人數已滿");
    expect(panel.textContent).not.toMatch(/（目前|undefined|NaN/);
    expect(panel.textContent).toContain("請會員稍候，有人離場後再刷卡入場。");
  });

  it("VENUE_FULL：容量被調低後在場人數超過容量，照實顯示「目前 70／60」", async () => {
    scan = () => fail(409, "VENUE_FULL", { current: 70, capacity: 60 });
    setup();
    await select("1");
    submit();
    expect((await screen.findByTestId("scan-result-deny")).textContent).toContain("人數已滿（目前 70／60）");
  });

  it("月票的剩餘次數顯示「不限」", async () => {
    scan = () => ok({ ticket: { id: 9, kind: "monthly", remaining_uses: null, end_date: "2026-12-01" } });
    setup();
    await select("1");
    submit();
    expect((await screen.findByTestId("scan-result-allow")).textContent).toContain("月票｜剩餘次數 不限");
  });

  it("NO_VALID_TICKET：紅色原因，建議行連到售票頁並帶會員編號", async () => {
    scan = () => fail(422, "NO_VALID_TICKET");
    setup();
    await select("1");
    submit();
    const panel = await screen.findByTestId("scan-result-deny");
    expect(panel.textContent).toContain("會員沒有可用的票券");
    expect(screen.getByRole("link", { name: "前往櫃台售票" }).getAttribute("href")).toBe("/s/tickets?member_no=M000001");
  });

  it.each([
    ["TICKET_EXPIRED", "會員的票券已過期"],
    ["TICKET_EXHAUSTED", "會員的票券次數已用完"],
    ["ALREADY_INSIDE", "會員已在場內"],
  ])("%s 顯示原因且沒有售票連結", async (code, text) => {
    scan = () => fail(code === "ALREADY_INSIDE" ? 409 : 422, code);
    setup();
    await select("1");
    submit();
    expect((await screen.findByTestId("scan-result-deny")).textContent).toContain(text);
    expect(screen.queryByRole("link", { name: "前往櫃台售票" })).toBeNull();
  });

  it("NOT_FOUND：查無可用的會員", async () => {
    scan = () => fail(404, "NOT_FOUND");
    setup();
    await select("1");
    submit();
    expect((await screen.findByTestId("scan-result-deny")).textContent).toContain("查無可用的會員");
  });

  it("VENUE_CLOSED outside_hours：建議行顯示開放時間", async () => {
    scan = () => fail(422, "VENUE_CLOSED", { reason: "outside_hours", open_time: "08:00", close_time: "22:00" });
    setup();
    await select("1");
    submit();
    const t = (await screen.findByTestId("scan-result-deny")).textContent!;
    expect(t).toContain("目前不在開放時間內（開放 08:00–22:00）");
    expect(t).toContain("本場地開放時間為 08:00–22:00。");
  });

  it.each([["maintenance", "此場地維修中，暫停開放"], ["disabled", "此場地已停用"]])("VENUE_CLOSED %s：沒有建議行", async (reason, text) => {
    scan = () => fail(422, "VENUE_CLOSED", { reason, open_time: "08:00", close_time: "22:00" });
    setup();
    await select("1");
    submit();
    const panel = await screen.findByTestId("scan-result-deny");
    expect(panel.textContent).toBe(text);
  });

  it("網路失敗：顯示連線失敗與重送，重送才再送一次（不自動重送）", async () => {
    scan = () => { throw new TypeError("network"); };
    setup();
    await select("1");
    submit();
    expect((await screen.findByTestId("scan-result-deny")).textContent).toContain("連線失敗，尚未確認是否已完成");
    expect(api.POST).toHaveBeenCalledTimes(1);
    scan = () => ok();
    fireEvent.click(screen.getByRole("button", { name: "重送" }));
    expect((await screen.findByTestId("scan-result-allow")).textContent).toContain("允許入場");
    expect(api.POST).toHaveBeenCalledTimes(2);
  });

  it("每次提交先清空面板，最近結果列出歷次", async () => {
    scan = () => fail(422, "NO_VALID_TICKET");
    setup();
    await select("1");
    submit();
    await screen.findByTestId("scan-result-deny");
    scan = () => ok();
    submit("M000002");
    await screen.findByTestId("scan-result-allow");
    expect(screen.queryByTestId("scan-result-deny")).toBeNull();
    expect(screen.getAllByRole("listitem").length).toBe(2);
  });

  it("場地清單載入失敗：顯示錯誤、輸入欄維持停用", async () => {
    venues = fail(500, "INTERNAL_ERROR");
    setup();
    expect(await screen.findByText(/無法載入場地清單/)).toBeTruthy();
    expect(input().disabled).toBe(true);
  });
});

const exitOk = (over: object = {}) => res(200, {
  entry_id: 1, member_no: "M000001", member_name: "王小明", venue_id: 1, venue_name: "健身房",
  entry_at: "2026-11-05T10:00:00+08:00", exit_at: "2026-11-05T10:40:00+08:00",
  stay_minutes: 40, billable_hours: 1, deducted: 0, shortfall_hours: 0, occupancy: 41, capacity: 60,
  ticket: { id: 9, kind: "punch_card", remaining_uses: 5, end_date: "2026-12-01" }, ...over,
});
const switchToExit = () => fireEvent.mouseDown(screen.getByRole("tab", { name: "離場" }), { button: 0 });

describe("EntryPage 離場模式（Story 5.7）", () => {
  it("Tabs：預設入場；切到離場後送出鈕與表單名稱改變、焦點回輸入欄、結果面板清空", async () => {
    setup();
    await select("1");
    submit();
    await screen.findByTestId("scan-result-allow");
    expect(screen.getByRole("tab", { name: "入場" }).getAttribute("aria-selected")).toBe("true");
    switchToExit();
    await waitFor(() => expect(screen.getByRole("tab", { name: "離場" }).getAttribute("aria-selected")).toBe("true"));
    expect(screen.queryByTestId("scan-result-allow")).toBeNull();
    expect(screen.getByRole("button", { name: "離場" })).toBeTruthy();
    expect(screen.getByRole("search").getAttribute("aria-label")).toBe("刷卡離場");
    await waitFor(() => expect(document.activeElement).toBe(input()));
  });

  it("離場成功：綠色「離場完成」，停留、計費、扣次、剩餘次數與「目前 N／M」；呼叫 exit-scan", async () => {
    scan = () => exitOk();
    setup();
    await select("1");
    switchToExit();
    await waitFor(() => expect(screen.getByRole("button", { name: "離場" })).toBeTruthy());
    submit(" m000001 ");
    const panel = await screen.findByTestId("scan-result-allow");
    expect(panel.textContent).toContain("離場完成");
    expect(panel.textContent).not.toContain("還差");
    expect(panel.textContent).toContain("停留未滿 1 小時｜計費 1 小時｜扣 0 次｜計次卡剩餘次數 5 次");
    expect(panel.textContent).toContain("目前 41／60");
    expect(vi.mocked(api.POST).mock.calls[0][0]).toBe("/api/v1/venues/{venue_id}/exit-scan");
    expect(vi.mocked(api.POST).mock.calls[0][1]).toMatchObject({ params: { path: { venue_id: 1 } }, body: { member_no: "M000001" } });
    expect(input().value).toBe("");
  });

  it("離場次數不足：標題「離場完成，還差 N 小時」仍為綠色，連到售票頁並預填會員編號", async () => {
    scan = () => exitOk({ stay_minutes: 150, billable_hours: 3, deducted: 1, shortfall_hours: 1, ticket: { id: 9, kind: "punch_card", remaining_uses: 0, end_date: "2026-12-01" } });
    setup();
    await select("1");
    switchToExit();
    await waitFor(() => expect(screen.getByRole("button", { name: "離場" })).toBeTruthy());
    submit();
    const panel = await screen.findByTestId("scan-result-allow");
    expect(panel.textContent).toContain("離場完成，還差 1 小時");
    expect(panel.textContent).toContain("停留 2 小時 30 分");
    expect(screen.getByRole("link", { name: "前往櫃台售票" }).getAttribute("href")).toBe("/s/tickets?member_no=M000001");
  });

  it("月票離場：剩餘次數「不限」、沒有售票連結", async () => {
    scan = () => exitOk({ stay_minutes: 120, billable_hours: 2, ticket: { id: 9, kind: "monthly", remaining_uses: null, end_date: "2026-12-01" } });
    setup();
    await select("1");
    switchToExit();
    await waitFor(() => expect(screen.getByRole("button", { name: "離場" })).toBeTruthy());
    submit();
    const panel = await screen.findByTestId("scan-result-allow");
    expect(panel.textContent).toContain("月票剩餘次數 不限");
    expect(panel.textContent).toContain("停留 2 小時｜");
    expect(screen.queryByRole("link", { name: "前往櫃台售票" })).toBeNull();
  });

  it("NO_ENTRY_RECORD：紅色「查無在場紀錄」＋建議行；播報前綴為「無法離場：」", async () => {
    scan = () => fail(404, "NO_ENTRY_RECORD");
    setup();
    await select("1");
    switchToExit();
    await waitFor(() => expect(screen.getByRole("button", { name: "離場" })).toBeTruthy());
    submit();
    const panel = await screen.findByTestId("scan-result-deny");
    expect(panel.textContent).toContain("查無在場紀錄");
    expect(panel.textContent).toContain("請確認會員編號與目前服務場地；閉館時系統已自動離場。");
    expect(document.querySelector('[role="alert"]')!.textContent).toContain("無法離場：查無在場紀錄");
  });

  it("離場網路失敗：重送仍走離場，不自動重送", async () => {
    scan = () => { throw new TypeError("network"); };
    setup();
    await select("1");
    switchToExit();
    await waitFor(() => expect(screen.getByRole("button", { name: "離場" })).toBeTruthy());
    submit();
    expect((await screen.findByTestId("scan-result-deny")).textContent).toContain("連線失敗，尚未確認是否已完成");
    scan = () => exitOk();
    fireEvent.click(screen.getByRole("button", { name: "重送" }));
    expect((await screen.findByTestId("scan-result-allow")).textContent).toContain("離場完成");
    expect(api.POST).toHaveBeenCalledTimes(2);
    expect(vi.mocked(api.POST).mock.calls[1][0]).toBe("/api/v1/venues/{venue_id}/exit-scan");
  });
});
