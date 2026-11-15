// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import TicketTypesPage from "./TicketTypesPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const om: Me = { kind: "staff", id: 1, role: "ops_manager", permissions: ["manage_ticket_type"] };
const ticket = (id: number, name: string, kind: string, uses: number | null, status = "active", venue = "健身房") => ({
  id, name, venue_id: venue === "健身房" ? 10 : 11, venue_name: venue, kind, uses, valid_days: 30, price: 1000, status,
  created_at: "2026-11-15T10:00:00+08:00",
});
const rows = [ticket(1, "健身房10次卡", "punch_card", 10), ticket(2, "泳池月票", "monthly", null, "inactive", "泳池")];
const entryVenues = [
  { id: 10, name: "健身房", usage_mode: "entry" },
  { id: 11, name: "泳池", usage_mode: "entry" },
];
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });

function setup(list: unknown[] = rows) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, om);
    if (path === "/api/v1/venues") return res(200, entryVenues);
    return res(200, list);
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <TicketTypesPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

describe("TicketTypesPage", () => {
  beforeEach(() => {
    vi.mocked(api.POST).mockReset();
    vi.mocked(api.PATCH).mockReset();
  });
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("清單顯示中文類型、場地與上架／下架徽章", async () => {
    setup();
    const table = await screen.findByRole("table", { name: "票種列表" });
    expect(within(table).getByText("計次卡")).toBeTruthy();
    expect(within(table).getByText("月票")).toBeTruthy();
    expect(within(table).getByText("上架", { selector: "span" })).toBeTruthy();
    expect(within(table).getByText("下架", { selector: "span" })).toBeTruthy();
    expect(document.title).toBe("票種設定｜運動中心");
  });

  it("場地下拉只向後端要入場制場地（帶 usage_mode=entry）", async () => {
    setup();
    await screen.findByRole("table", { name: "票種列表" });
    await waitFor(() =>
      expect(vi.mocked(api.GET).mock.calls.find((c) => c[0] === "/api/v1/venues")?.[1]).toEqual({
        params: { query: { usage_mode: "entry" } },
      }),
    );
  });

  it("空清單顯示「尚無資料」與「新增」", async () => {
    setup([]);
    expect((await screen.findByText(/尚無資料/)).textContent).toContain("新增");
    expect(screen.getByRole("button", { name: "新增" })).toBeTruthy();
  });

  it("只有計次卡顯示次數欄；改選其他類型時次數欄消失且不送出", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(res(201, ticket(9, "單次", "single", null)) as never);
    fireEvent.click(await screen.findByRole("button", { name: "新增" }));
    const form = await screen.findByRole("form", { name: "新增票種" });
    expect(within(form).queryByLabelText("次數")).toBeNull();
    fireEvent.keyDown(within(form).getByRole("combobox", { name: "票種類型" }), { key: "Enter" });
    fireEvent.click(await screen.findByRole("option", { name: "計次卡" }));
    fireEvent.change(within(form).getByLabelText("次數"), { target: { value: "10" } });
    fireEvent.keyDown(within(form).getByRole("combobox", { name: "票種類型" }), { key: "Enter" });
    fireEvent.click(await screen.findByRole("option", { name: "單次票" }));
    expect(within(form).queryByLabelText("次數")).toBeNull();
    fireEvent.change(within(form).getByLabelText("票種名稱"), { target: { value: " 單次 " } });
    fireEvent.change(within(form).getByLabelText("有效天數"), { target: { value: "1" } });
    fireEvent.change(within(form).getByLabelText("價格（元）"), { target: { value: "150" } });
    fireEvent.keyDown(within(form).getByRole("combobox", { name: "適用場地" }), { key: "Enter" });
    const options = await screen.findAllByRole("option");
    expect(options.map((o) => o.textContent)).toEqual(["健身房", "泳池"]); // 只列入場制場地
    fireEvent.click(options[0]);
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/v1/ticket-types", {
        body: { name: "單次", venue_id: 10, kind: "single", valid_days: 1, price: 150 },
      }),
    );
  });

  it("計次卡缺次數：行內錯誤、不送出", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "新增" }));
    const form = await screen.findByRole("form", { name: "新增票種" });
    fireEvent.keyDown(within(form).getByRole("combobox", { name: "票種類型" }), { key: "Enter" });
    fireEvent.click(await screen.findByRole("option", { name: "計次卡" }));
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    expect(await within(form).findByText("次數須為 1～999 的整數")).toBeTruthy();
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("後端回 TICKET_VENUE_NOT_ENTRY：顯示中文訊息", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(422, "TICKET_VENUE_NOT_ENTRY") as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：健身房10次卡" }));
    const form = await screen.findByRole("form", { name: "編輯票種" });
    fireEvent.change(within(form).getByLabelText("價格（元）"), { target: { value: "1200" } });
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    expect(await within(form).findByText("票種只能適用於入場制場地")).toBeTruthy();
  });

  it("編輯改為月票：送出 kind 與 uses: null", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, ticket(1, "健身房10次卡", "monthly", null)) as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：健身房10次卡" }));
    const form = await screen.findByRole("form", { name: "編輯票種" });
    fireEvent.keyDown(within(form).getByRole("combobox", { name: "票種類型" }), { key: "Enter" });
    fireEvent.click(await screen.findByRole("option", { name: "月票" }));
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/ticket-types/{ticket_type_id}", {
        params: { path: { ticket_type_id: 1 } }, body: { kind: "monthly", uses: null },
      }),
    );
  });

  it("下架先開確認（含說明文字），確認後送 status=inactive", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, ticket(1, "健身房10次卡", "punch_card", 10, "inactive")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "下架：健身房10次卡" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText("下架後會員將無法購買此票種，已售出的票券不受影響。")).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(within(dialog).getByRole("button", { name: "返回" })));
    fireEvent.click(within(dialog).getByRole("button", { name: "確認下架" }));
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/ticket-types/{ticket_type_id}", {
        params: { path: { ticket_type_id: 1 } }, body: { status: "inactive" },
      }),
    );
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  });

  it("下架按返回不送出", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "下架：健身房10次卡" }));
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(api.PATCH).not.toHaveBeenCalled();
  });

  it("上架直接送出、不開確認", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, ticket(2, "泳池月票", "monthly", null)) as never);
    fireEvent.click(await screen.findByRole("button", { name: "上架：泳池月票" }));
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/ticket-types/{ticket_type_id}", {
        params: { path: { ticket_type_id: 2 } }, body: { status: "active" },
      }),
    );
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("下架失敗：對話保持開啟、就地顯示錯誤並重新抓清單", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(404, "NOT_FOUND") as never);
    fireEvent.click(await screen.findByRole("button", { name: "下架：健身房10次卡" }));
    const dialog = await screen.findByRole("alertdialog");
    const before = vi.mocked(api.GET).mock.calls.filter((c) => (c as unknown[])[0] === "/api/v1/ticket-types").length;
    fireEvent.click(within(dialog).getByRole("button", { name: "確認下架" }));
    expect(await within(dialog).findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    await waitFor(() =>
      expect(vi.mocked(api.GET).mock.calls.filter((c) => (c as unknown[])[0] === "/api/v1/ticket-types").length).toBeGreaterThan(before),
    );
  });

  it("上架成功不會關掉正在填寫的編輯表單", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, ticket(2, "泳池月票", "monthly", null)) as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：健身房10次卡" }));
    await screen.findByRole("form", { name: "編輯票種" });
    fireEvent.click(screen.getByRole("button", { name: "上架：泳池月票" }));
    await waitFor(() => expect(api.PATCH).toHaveBeenCalled());
    expect(await screen.findByText("已上架：泳池月票")).toBeTruthy();
    expect(screen.getByRole("form", { name: "編輯票種" })).toBeTruthy();
  });

  it("場地清單載入失敗時顯示錯誤", async () => {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return res(200, om);
      if (path === "/api/v1/venues") return fail(500, "INTERNAL_ERROR");
      return res(200, rows);
    }) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <AuthProvider>
            <TicketTypesPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText(/場地清單載入失敗/)).toBeTruthy();
  });
});
