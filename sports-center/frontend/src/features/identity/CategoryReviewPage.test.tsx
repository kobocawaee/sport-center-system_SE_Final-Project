// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import CategoryReviewPage from "./CategoryReviewPage";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const reviewer: Me = { kind: "staff", id: 1, role: "front_desk", permissions: ["review_category"] };
const res = (status: number, data?: unknown, error?: unknown) => ({ data, error, response: { status } });
const fail = (status: number, code: string) => res(status, undefined, { error: { code, message: "x", details: {} } });

const first = {
  id: 11, member_no: "M000001", member_name: "王小明", member_category: "general", document_type: "pdf",
  category: "senior", created_at: "2026-11-12T09:30:00+08:00",
};
const second = {
  id: 12, member_no: "M000002", member_name: "林小美", member_category: "senior", document_type: "image",
  category: "local_resident", created_at: "2026-11-13T10:00:00+08:00",
};

let pending: unknown[] = [first, second];
const reviewCalls = () => vi.mocked(api.POST).mock.calls.filter((c) => String(c[0]).endsWith("/review"));

function setup(rows: unknown[] = [first, second]) {
  pending = rows;
  vi.mocked(api.GET).mockImplementation((async (path: string) =>
    path === "/api/v1/auth/me" ? res(200, reviewer) : res(200, pending)) as never);
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <AuthProvider>
          <CategoryReviewPage />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("CategoryReviewPage：清單與預覽", () => {
  it("title、h1 焦點；列出會員編號、姓名、目前與申請身分別、申請時間（順序依後端）", async () => {
    setup();
    const h1 = await screen.findByRole("heading", { name: "身分別審核", level: 1 });
    expect(document.title).toBe("身分別審核｜運動中心");
    expect(document.activeElement).toBe(h1);
    const rows = await screen.findAllByRole("row");
    const cells = (r: HTMLElement) => within(r).getAllByRole("cell").slice(0, 5).map((c) => c.textContent);
    expect(cells(rows[1])).toEqual(["M000001", "王小明", "一般", "長者", "2026-11-12 09:30"]);
    expect(cells(rows[2])).toEqual(["M000002", "林小美", "長者", "在地居民", "2026-11-13 10:00"]);
  });

  it("空清單顯示「目前沒有待審核的申請」", async () => {
    setup([]);
    expect(await screen.findByText("目前沒有待審核的申請")).toBeTruthy();
    expect(screen.queryByRole("table")).toBeNull();
  });

  it("PDF 以新分頁連結開啟（rel=noopener）；圖片以內嵌預覽（展開鈕、alt）", async () => {
    setup();
    const link = await screen.findByRole("link", { name: /開啟證明文件.*王小明/ });
    expect(link.getAttribute("href")).toBe("/api/v1/category-applications/11/certificate");
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toContain("noopener");
    const btn = screen.getByRole("button", { name: /預覽證明文件.*林小美/ });
    expect(btn.getAttribute("aria-expanded")).toBe("false");
    fireEvent.click(btn);
    const img = await screen.findByAltText("林小美（M000002）的證明文件");
    expect(img.getAttribute("src")).toBe("/api/v1/category-applications/12/certificate");
    expect(btn.getAttribute("aria-expanded")).toBe("true");
    fireEvent.error(img);
    expect((await screen.findByRole("alert")).textContent).toContain("無法載入證明文件");
  });
});

describe("CategoryReviewPage：通過", () => {
  it("確認對話：先顯示後果，按「確認通過」才送出；成功後該列消失並顯示結果", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(res(200, { id: 11, category: "senior", status: "approved", reject_reason: null, created_at: first.created_at }) as never);
    fireEvent.click(await screen.findByRole("button", { name: "通過：王小明（M000001）申請長者" }));
    const dialog = await screen.findByRole("alertdialog", { name: "通過申請" });
    expect(dialog.textContent).toContain("身分別會立即變為「長者」");
    expect(reviewCalls()).toHaveLength(0);
    fireEvent.click(within(dialog).getByRole("button", { name: "確認通過" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(reviewCalls()).toHaveLength(1);
    expect(reviewCalls()[0][1]).toMatchObject({ params: { path: { application_id: 11 } }, body: { decision: "approve" } });
    expect(screen.queryByText("王小明")).toBeNull();
    expect(screen.getByRole("status").textContent).toContain("已通過 王小明 的申請");
  });

  it("按「返回」不送出", async () => {
    setup();
    fireEvent.click(await screen.findByRole("button", { name: /通過：王小明/ }));
    fireEvent.click(within(await screen.findByRole("alertdialog")).getByRole("button", { name: "返回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(reviewCalls()).toHaveLength(0);
  });

  it("失敗（ALREADY_REVIEWED）：對話保持開啟、就地 role=alert 顯示錯誤並取得焦點、重新抓清單", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(fail(409, "ALREADY_REVIEWED") as never);
    const before = vi.mocked(api.GET).mock.calls.length;
    fireEvent.click(await screen.findByRole("button", { name: /通過：王小明/ }));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認通過" }));
    const alert = await within(dialog).findByRole("alert");
    expect(alert.textContent).toContain("此申請已被審核過");
    await waitFor(() => expect(document.activeElement).toBe(alert));
    expect(screen.getByRole("alertdialog")).toBeTruthy();
    expect(within(dialog).getByRole("button", { name: "確認通過" }).hasAttribute("disabled")).toBe(false);
    await waitFor(() => expect(vi.mocked(api.GET).mock.calls.length).toBeGreaterThan(before));
  });
});

describe("CategoryReviewPage：駁回", () => {
  const openReject = async () => {
    fireEvent.click(await screen.findByRole("button", { name: /駁回：林小美/ }));
    return screen.findByRole("alertdialog", { name: "駁回申請" });
  };

  it("原因必填：空白不送出，欄位 aria-invalid 並顯示行內錯誤", async () => {
    setup();
    const dialog = await openReject();
    const box = within(dialog).getByLabelText("駁回原因（必填）");
    fireEvent.change(box, { target: { value: "   " } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認駁回" }));
    expect(await within(dialog).findByText("請填寫駁回原因")).toBeTruthy();
    expect(box.getAttribute("aria-invalid")).toBe("true");
    expect(reviewCalls()).toHaveLength(0);
  });

  it("填原因後送出（去頭尾空白）；成功後關閉對話、該列消失", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(res(200, { id: 12, category: "local_resident", status: "rejected", reject_reason: "證件模糊", created_at: second.created_at }) as never);
    const dialog = await openReject();
    fireEvent.change(within(dialog).getByLabelText("駁回原因（必填）"), { target: { value: " 證件模糊 " } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認駁回" }));
    await waitFor(() => expect(screen.queryByRole("alertdialog")).toBeNull());
    expect(reviewCalls()[0][1]).toMatchObject({ params: { path: { application_id: 12 } }, body: { decision: "reject", reason: "證件模糊" } });
    expect(screen.queryByText("林小美")).toBeNull();
    expect(screen.getByRole("status").textContent).toContain("已駁回 林小美 的申請");
  });

  it("失敗時對話保持開啟、保留已填原因並就地顯示錯誤", async () => {
    setup();
    vi.mocked(api.POST).mockResolvedValue(fail(403, "FORBIDDEN") as never);
    const dialog = await openReject();
    fireEvent.change(within(dialog).getByLabelText("駁回原因（必填）"), { target: { value: "不符" } });
    fireEvent.click(within(dialog).getByRole("button", { name: "確認駁回" }));
    expect((await within(dialog).findByRole("alert")).textContent).toContain("您沒有權限執行此操作");
    expect((within(dialog).getByLabelText("駁回原因（必填）") as HTMLTextAreaElement).value).toBe("不符");
  });
});

describe("CategoryReviewPage：登入逾時與其他", () => {
  const logoutCalls = () => vi.mocked(api.POST).mock.calls.filter((c) => String(c[0]).endsWith("/auth/logout"));

  it("審核時 UNAUTHENTICATED：登出（導向登入由路由處理），對話內仍顯示錯誤", async () => {
    setup();
    vi.mocked(api.POST).mockImplementation((async (path: string) =>
      path.endsWith("/review") ? fail(401, "UNAUTHENTICATED") : res(204)) as never);
    fireEvent.click(await screen.findByRole("button", { name: /通過：王小明/ }));
    const dialog = await screen.findByRole("alertdialog");
    fireEvent.click(within(dialog).getByRole("button", { name: "確認通過" }));
    expect((await within(dialog).findByRole("alert")).textContent).toBeTruthy();
    await waitFor(() => expect(logoutCalls()).toHaveLength(1));
  });

  it("清單載入 UNAUTHENTICATED：登出", async () => {
    pending = [];
    vi.mocked(api.GET).mockImplementation((async (path: string) =>
      path === "/api/v1/auth/me" ? res(200, reviewer) : fail(401, "UNAUTHENTICATED")) as never);
    vi.mocked(api.POST).mockResolvedValue(res(204) as never);
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <AuthProvider>
            <CategoryReviewPage />
          </AuthProvider>
        </MemoryRouter>
      </QueryClientProvider>,
    );
    await waitFor(() => expect(logoutCalls()).toHaveLength(1));
  });

  it("圖片載入失敗後收合再展開：重設錯誤並重新載入圖片", async () => {
    setup();
    const btn = await screen.findByRole("button", { name: /預覽證明文件.*林小美/ });
    fireEvent.click(btn);
    fireEvent.error(await screen.findByAltText("林小美（M000002）的證明文件"));
    expect(await screen.findByRole("alert")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: /收合證明文件.*林小美/ }));
    fireEvent.click(screen.getByRole("button", { name: /預覽證明文件.*林小美/ }));
    expect(await screen.findByAltText("林小美（M000002）的證明文件")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
