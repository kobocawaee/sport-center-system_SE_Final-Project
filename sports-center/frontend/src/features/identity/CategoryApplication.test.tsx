// @vitest-environment jsdom
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import CategoryApplication from "./CategoryApplication";
import { MEMBER_ME_KEY, type MemberMe } from "./useMemberMe";

const base: MemberMe = {
  id: 1, member_no: "M000388", name: "劉阿杰", birth_date: "1990-05-01",
  phone: "0912345678", email: "a@x.com", category: "general", latest_application: null,
};
const created = { id: 7, category: "senior", status: "pending", reject_reason: null, created_at: "2026-11-13T10:00:00+08:00" };

// 與個人頁相同：區塊的資料來自 query 快取，送出成功後快取更新才會重繪
function Host({ initial }: { initial: MemberMe }) {
  const { data } = useQuery({ queryKey: MEMBER_ME_KEY, queryFn: () => initial, initialData: initial, staleTime: Infinity });
  return <CategoryApplication member={data} />;
}

function setup(member: MemberMe) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  render(
    <QueryClientProvider client={qc}>
      <Host initial={member} />
    </QueryClientProvider>,
  );
  return qc;
}

function pick(category: string, file: File) {
  fireEvent.change(screen.getByLabelText("申請身分別"), { target: { value: category } });
  fireEvent.change(screen.getByLabelText("證明文件"), { target: { files: [file] } });
}
const pdf = () => new File(["%PDF-1.4"], "proof.pdf", { type: "application/pdf" });
const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });

describe("CategoryApplication", () => {
  beforeEach(() => vi.stubGlobal("fetch", vi.fn()));
  afterEach(() => {
    cleanup();
    vi.unstubAllGlobals();
  });

  it("顯示目前身分別；選項不含一般與目前身分別", () => {
    setup({ ...base, category: "senior" });
    expect(screen.getByText("長者")).toBeTruthy();
    const options = screen.getAllByRole("option").map((o) => o.textContent);
    expect(options).toEqual(["請選擇", "身心障礙", "在地居民"]);
  });

  it("送出成功：以 multipart 上傳、顯示審核中並收起表單", async () => {
    vi.mocked(fetch).mockResolvedValue(json(201, created));
    setup(base);
    pick("senior", pdf());
    fireEvent.click(screen.getByRole("button", { name: "送出申請" }));
    await waitFor(() => expect(screen.getByTestId("application-status").textContent).toBe("審核中"));
    const [url, init] = vi.mocked(fetch).mock.calls[0];
    expect(url).toBe("/api/v1/category-applications");
    const body = (init as RequestInit).body as FormData;
    expect(body.get("category")).toBe("senior");
    expect((body.get("file") as File).name).toBe("proof.pdf");
    expect(screen.queryByRole("button", { name: "送出申請" })).toBeNull();
  });

  it("前端預檢：格式不符與過大不送出請求", () => {
    setup(base);
    pick("senior", new File(["x"], "a.exe"));
    fireEvent.click(screen.getByRole("button", { name: "送出申請" }));
    expect(screen.getByRole("alert").textContent).toContain("JPG、PNG 或 PDF");
    const big = new File([new Uint8Array(5_242_881)], "a.pdf");
    fireEvent.change(screen.getByLabelText("證明文件"), { target: { files: [big] } });
    fireEvent.click(screen.getByRole("button", { name: "送出申請" }));
    expect(screen.getByRole("alert").textContent).toContain("較小的檔案");
    expect(fetch).not.toHaveBeenCalled();
  });

  it("未選身分別或檔案", () => {
    setup(base);
    fireEvent.click(screen.getByRole("button", { name: "送出申請" }));
    expect(screen.getByRole("alert").textContent).toContain("請選擇要申請的身分別");
    fireEvent.change(screen.getByLabelText("申請身分別"), { target: { value: "senior" } });
    fireEvent.click(screen.getByRole("button", { name: "送出申請" }));
    expect(screen.getByRole("alert").textContent).toContain("請選擇證明文件");
  });

  it("伺服器回 FILE_TOO_LARGE：顯示對應訊息並保留選擇", async () => {
    vi.mocked(fetch).mockResolvedValue(json(422, { error: { code: "FILE_TOO_LARGE", message: "x", details: {} } }));
    setup(base);
    pick("disabled", pdf());
    fireEvent.click(screen.getByRole("button", { name: "送出申請" }));
    expect((await screen.findByRole("alert")).textContent).toContain("檔案超過 5 MB");
    expect((screen.getByLabelText("申請身分別") as HTMLSelectElement).value).toBe("disabled");
  });

  it("審核中：顯示狀態，沒有申請表單", () => {
    setup({ ...base, latest_application: created });
    expect(screen.getByTestId("application-status").textContent).toBe("審核中");
    expect(screen.queryByLabelText("證明文件")).toBeNull();
  });

  it("已駁回：顯示駁回原因，可重新申請", () => {
    setup({ ...base, latest_application: { ...created, status: "rejected", reject_reason: "文件模糊" } });
    expect(screen.getByTestId("application-status").textContent).toBe("已駁回");
    expect(screen.getByRole("status").textContent).toContain("文件模糊");
    expect(screen.getByLabelText("證明文件")).toBeTruthy();
  });

  it("駁回原因以句號結尾時不重複標點", () => {
    setup({ ...base, latest_application: { ...created, status: "rejected", reject_reason: "文件模糊。" } });
    expect(screen.getByRole("status").textContent).toBe("申請未通過：文件模糊。可重新申請。");
  });

  it("檔案錯誤時 aria-describedby 同時保留格式提示與錯誤訊息", async () => {
    setup(base);
    pick("disabled", new File(["x"], "a.exe"));
    fireEvent.click(screen.getByRole("button", { name: "送出申請" }));
    await screen.findByRole("alert");
    expect(screen.getByLabelText("證明文件").getAttribute("aria-describedby")).toBe("ca-help ca-error");
  });
});
