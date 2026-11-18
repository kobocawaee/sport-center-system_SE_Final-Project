// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import CoursesPage from "./CoursesPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const om: Me = { kind: "staff", id: 1, role: "ops_manager", permissions: ["manage_course"] };
const course = (id: number, name: string, status = "active", coach = "教練一") => ({
  id, name, coach_id: coach === "教練一" ? 20 : 21, coach_name: coach, classroom_id: 30, classroom_name: "韻律教室",
  seat_limit: 2, price: 400, description: "入門課", status, created_at: "2026-11-18T10:00:00+08:00",
});
const rows = [course(1, "瑜珈入門"), course(2, "飛輪", "inactive", "教練二")];
const coaches = [{ id: 20, name: "教練一" }, { id: 21, name: "教練二" }];
const classrooms = [{ id: 30, name: "韻律教室", usage_mode: "course" }, { id: 31, name: "小教室", usage_mode: "course" }];
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string, details = {}) => res(status, undefined, { error: { code, message: "x", details } });

function setup(list: unknown[] = rows) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return res(200, om);
    if (path === "/api/v1/venues") return res(200, classrooms);
    if (path === "/api/v1/coaches") return res(200, coaches);
    return res(200, list);
  }) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <CoursesPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

async function pick(form: HTMLElement, label: string, option: string) {
  fireEvent.keyDown(within(form).getByRole("combobox", { name: label }), { key: "Enter" });
  fireEvent.click(await screen.findByRole("option", { name: option }));
}

describe("CoursesPage", () => {
  beforeEach(() => {
    vi.mocked(api.POST).mockReset();
    vi.mocked(api.PATCH).mockReset();
  });
  afterEach(() => {
    cleanup();
    vi.resetAllMocks();
  });

  it("清單顯示教練、教室與上架／下架徽章", async () => {
    setup();
    const table = await screen.findByRole("table", { name: "課程列表" });
    expect(within(table).getByText("瑜珈入門")).toBeTruthy();
    expect(within(table).getByText("教練二")).toBeTruthy();
    expect(within(table).getByText("上架", { selector: "span" })).toBeTruthy();
    expect(within(table).getByText("下架", { selector: "span" })).toBeTruthy();
    expect(document.title).toBe("課程設定｜運動中心");
  });

  it("教室下拉只向後端要課程制場地（usage_mode=course）", async () => {
    setup();
    await screen.findByRole("table", { name: "課程列表" });
    await waitFor(() =>
      expect(vi.mocked(api.GET).mock.calls.find((c) => c[0] === "/api/v1/venues")?.[1]).toEqual({
        params: { query: { usage_mode: "course" } },
      }),
    );
  });

  it("空清單顯示「尚無資料」與「新增」", async () => {
    setup([]);
    expect((await screen.findByText(/尚無資料/)).textContent).toContain("新增");
    expect(screen.getByRole("button", { name: "新增" })).toBeTruthy();
  });

  it("新增：教練與教室下拉有選項，送出完整內容（說明去空白）", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(res(201, course(9, "新課")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "新增" }));
    const form = await screen.findByRole("form", { name: "新增課程" });
    fireEvent.change(within(form).getByLabelText("課程名稱"), { target: { value: " 新課 " } });
    await pick(form, "教練", "教練一");
    await pick(form, "教室", "韻律教室");
    fireEvent.change(within(form).getByLabelText("名額"), { target: { value: "2" } });
    fireEvent.change(within(form).getByLabelText("價格（元）"), { target: { value: "400" } });
    fireEvent.change(within(form).getByLabelText("說明（選填）"), { target: { value: " 說明 " } });
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    await waitFor(() =>
      expect(api.POST).toHaveBeenCalledWith("/api/v1/courses", {
        body: { name: "新課", coach_id: 20, classroom_id: 30, seat_limit: 2, price: 400, description: "說明" },
      }),
    );
  });

  it("必填缺漏：行內錯誤、不送出", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "新增" }));
    const form = await screen.findByRole("form", { name: "新增課程" });
    fireEvent.click(within(form).getByRole("button", { name: "新增" }));
    expect(await within(form).findByText("請填寫課程名稱")).toBeTruthy();
    expect(form.querySelector("#course-coach-error")?.textContent).toBe("請選擇教練"); // 下拉的 placeholder 也是同一句，所以以錯誤列的 id 查
    expect(form.querySelector("#course-classroom-error")?.textContent).toBe("請選擇教室");
    expect(api.POST).not.toHaveBeenCalled();
  });

  it("後端回 SEAT_LIMIT_EXCEEDS_CAPACITY：名額欄顯示中文訊息", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(422, "SEAT_LIMIT_EXCEEDS_CAPACITY") as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：瑜珈入門" }));
    const form = await screen.findByRole("form", { name: "編輯課程" });
    fireEvent.change(within(form).getByLabelText("名額"), { target: { value: "99" } });
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    expect(await within(form).findByText("名額不可超過教室容量")).toBeTruthy();
  });

  it("編輯只送有變動的欄位；沒有變動直接關閉不送出；清空說明送 null", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, course(1, "瑜珈入門")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：瑜珈入門" }));
    let form = await screen.findByRole("form", { name: "編輯課程" });
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    await waitFor(() => expect(screen.queryByRole("form", { name: "編輯課程" })).toBeNull());
    expect(api.PATCH).not.toHaveBeenCalled();
    fireEvent.click(await screen.findByRole("button", { name: "編輯：瑜珈入門" }));
    form = await screen.findByRole("form", { name: "編輯課程" });
    await pick(form, "教練", "教練二");
    fireEvent.change(within(form).getByLabelText("說明（選填）"), { target: { value: "" } });
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/courses/{course_id}", {
        params: { path: { course_id: 1 } }, body: { coach_id: 21, description: null },
      }),
    );
  });

  it("改教練衝突 409：表單列出衝突場次與 course_update 建議行，且重新抓清單", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(
      fail(409, "COURSE_SCHEDULE_CONFLICT", {
        context: "course_update",
        sessions: [{ id: 5, course_id: 2, course_name: "飛輪", start_at: "2026-11-20T10:00:00+08:00", end_at: "2026-11-20T11:00:00+08:00", reason: "coach" }],
      }) as never,
    );
    fireEvent.click(await screen.findByRole("button", { name: "編輯：瑜珈入門" }));
    const form = await screen.findByRole("form", { name: "編輯課程" });
    await pick(form, "教練", "教練二");
    const before = vi.mocked(api.GET).mock.calls.filter((c) => (c as unknown[])[0] === "/api/v1/courses").length;
    fireEvent.click(within(form).getByRole("button", { name: "儲存" }));
    expect((await within(form).findByRole("alert")).textContent).toContain("場次時間衝突");
    expect(within(form).getByText("請改選其他教練或教室，或先調整衝突的場次。")).toBeTruthy();
    const items = within(within(form).getByRole("list", { name: "衝突場次" })).getAllByRole("listitem");
    expect(items.map((i) => i.textContent)).toEqual(["2026/11/20 10:00–11:00　飛輪（教練衝突）"]);
    await waitFor(() =>
      expect(vi.mocked(api.GET).mock.calls.filter((c) => (c as unknown[])[0] === "/api/v1/courses").length).toBeGreaterThan(before),
    );
  });

  it("下架先開確認（含說明文字），確認後送 status=inactive", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, course(1, "瑜珈入門", "inactive")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "下架：瑜珈入門" }));
    const dialog = await screen.findByRole("alertdialog");
    expect(within(dialog).getByText("下架後會員將無法報名此課程；已排定的場次與既有報名不受影響。")).toBeTruthy();
    await waitFor(() => expect(document.activeElement).toBe(within(dialog).getByRole("button", { name: "返回" })));
    fireEvent.click(within(dialog).getByRole("button", { name: "確認下架" }));
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/courses/{course_id}", {
        params: { path: { course_id: 1 } }, body: { status: "inactive" },
      }),
    );
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
  });

  it("下架按返回不送出", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: "下架：瑜珈入門" }));
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(api.PATCH).not.toHaveBeenCalled();
  });

  it("上架直接送出、不開確認", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, course(2, "飛輪")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "上架：飛輪" }));
    await waitFor(() =>
      expect(api.PATCH).toHaveBeenCalledWith("/api/v1/courses/{course_id}", {
        params: { path: { course_id: 2 } }, body: { status: "active" },
      }),
    );
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });

  it("下架失敗：對話保持開啟、就地顯示錯誤並重新抓清單", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(fail(404, "NOT_FOUND") as never);
    fireEvent.click(await screen.findByRole("button", { name: "下架：瑜珈入門" }));
    const dialog = await screen.findByRole("alertdialog");
    const before = vi.mocked(api.GET).mock.calls.filter((c) => (c as unknown[])[0] === "/api/v1/courses").length;
    fireEvent.click(within(dialog).getByRole("button", { name: "確認下架" }));
    expect(await within(dialog).findByRole("alert")).toBeTruthy();
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    await waitFor(() =>
      expect(vi.mocked(api.GET).mock.calls.filter((c) => (c as unknown[])[0] === "/api/v1/courses").length).toBeGreaterThan(before),
    );
  });

  it("上架成功不會關掉正在填寫的編輯表單", async () => {
    setup();
    vi.mocked(api.PATCH).mockResolvedValue(res(200, course(2, "飛輪")) as never);
    fireEvent.click(await screen.findByRole("button", { name: "編輯：瑜珈入門" }));
    await screen.findByRole("form", { name: "編輯課程" });
    fireEvent.click(screen.getByRole("button", { name: "上架：飛輪" }));
    await waitFor(() => expect(api.PATCH).toHaveBeenCalled());
    expect(await screen.findByText("已上架：飛輪")).toBeTruthy();
    expect(screen.getByRole("form", { name: "編輯課程" })).toBeTruthy();
  });

  it("教練清單載入失敗時顯示錯誤", async () => {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return res(200, om);
      if (path === "/api/v1/coaches") return fail(500, "INTERNAL_ERROR");
      if (path === "/api/v1/venues") return res(200, classrooms);
      return res(200, rows);
    }) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <AuthProvider>
            <CoursesPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    expect(await screen.findByText(/教練或教室清單載入失敗/)).toBeTruthy();
  });
});
