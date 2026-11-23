// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, describe, expect, it, vi } from "vitest";
import App from "../../App";
import { api } from "../../api/client";
import { AuthProvider } from "../auth/AuthProvider";
import type { Me } from "../auth/permissions";
import { COURSES, VENUES } from "./homeContent";

vi.mock("../../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn(), PATCH: vi.fn() } }));

const member: Me = { kind: "member", id: 1, role: null, permissions: ["edit_profile"] };
const res = (status: number, data?: unknown) => ({ data, error: undefined, response: { status, ok: status < 400 } });
const venues = [
  { venue_id: 1, name: "健身房", current: 18, capacity: 60 },
  { venue_id: 2, name: "泳池", current: 40, capacity: 40 },
];

function mock(me: Me | null) {
  vi.mocked(api.GET).mockImplementation((async (path: string) => {
    if (path === "/api/v1/auth/me") return me ? res(200, me) : res(401);
    if (path === "/api/v1/members/me")
      return res(200, { id: 1, member_no: "M000388", name: "劉阿杰", birth_date: "1990-05-01", phone: "0912345678", email: "a@x.com", category: "general" });
    if (path === "/api/v1/venues/occupancy") return res(200, venues);
    return res(404);
  }) as never);
}

function renderHome() {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <App />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

describe("訪客首頁", () => {
  it("依序有主視覺、在場人數、場館、課程、三步驟、營業資訊、橫幅與頁尾", async () => {
    mock(null);
    const { container } = renderHome();
    expect(await screen.findByRole("heading", { level: 1, name: /在家附近運動/ })).toBeTruthy();
    const order = ["現在人多嗎？", "場館設施", "熱門課程", "第一次來？三步驟開始", "營業資訊", "準備好動起來了嗎？"];
    const heads = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(heads).toEqual(order);
    for (const v of VENUES) expect(screen.getByRole("heading", { level: 3, name: new RegExp(v.name) })).toBeTruthy();
    for (const c of COURSES) expect(screen.getByRole("link", { name: c.name })).toBeTruthy();
    expect(container.querySelector("footer")).toBeTruthy();
    expect(await screen.findByText("18／60")).toBeTruthy();
    expect(screen.getByText("已滿")).toBeTruthy();
  });

  it("CTA：註冊導向 /register、看看場館為頁內錨點；課程卡與查看全部課程導向 /register", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    expect(screen.getByRole("link", { name: "免費註冊會員" }).getAttribute("href")).toBe("/register");
    expect(screen.getByRole("link", { name: "看看場館" }).getAttribute("href")).toBe("#venues");
    expect(document.getElementById("venues")).toBeTruthy();
    expect(screen.getByRole("link", { name: "查看全部課程" }).getAttribute("href")).toBe("/register");
    for (const c of COURSES) expect(screen.getByRole("link", { name: c.name }).getAttribute("href")).toBe("/register");
    expect(screen.getByRole("link", { name: "立即註冊" }).getAttribute("href")).toBe("/register");
  });

  it("場館卡不是連結：訪客主區沒有任何指向 /m/ 的連結，場館卡內也沒有連結", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    expect(screen.getByRole("main").querySelector('a[href^="/m/"]')).toBeNull();
    const venueSection = screen.getByRole("heading", { name: "場館設施" }).closest("section")!;
    expect(venueSection.querySelector("a")).toBeNull();
  });

  it("身分確認前不顯示訪客首頁；確認為會員後也沒有訪客內容", async () => {
    let release!: (v: unknown) => void;
    const pending = new Promise((r) => (release = r));
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return pending;
      if (path === "/api/v1/venues/occupancy") return res(200, venues);
      return res(404);
    }) as never);
    const { container } = renderHome();
    await Promise.resolve();
    expect(container.textContent).not.toContain("免費註冊會員");
    expect(screen.queryByRole("heading", { level: 1, name: /在家附近運動/ })).toBeNull();
    release(res(200, memberWith(ALL)));
    await screen.findByRole("heading", { name: "場館設施" });
    expect(container.textContent).not.toContain("免費註冊會員");
  });

  it("畫面上沒有「後端狀態」「API」「資料庫」，也不呼叫 health", async () => {
    mock(null);
    const { container } = renderHome();
    await screen.findByRole("heading", { level: 1 });
    for (const t of ["後端狀態", "API", "資料庫"]) expect(container.textContent).not.toContain(t);
    expect(vi.mocked(api.GET).mock.calls.some((c) => c[0] === "/api/v1/health")).toBe(false);
  });

  it("在場人數區塊不設 live region", async () => {
    mock(null);
    renderHome();
    const sec = (await screen.findByRole("heading", { name: "現在人多嗎？" })).closest("section")!;
    expect(await within(sec).findByText("18／60")).toBeTruthy();
    expect(sec.querySelector("[aria-live],[role=status],[role=alert]")).toBeNull();
  });

  it("插圖都有渲染：主視覺與地圖帶 role=img 與中文 aria-label，其餘裝飾圖 aria-hidden", async () => {
    mock(null);
    const { container } = renderHome();
    await screen.findByRole("heading", { level: 1 });
    const imgs = screen.getAllByRole("img");
    expect(imgs).toHaveLength(2);
    for (const i of imgs) expect(i.getAttribute("aria-label")).toMatch(/[一-鿿]/);
    // 6 場館 + 3 步驟 = 9 張裝飾圖
    const decorative = container.querySelectorAll('svg[aria-hidden="true"]');
    expect(decorative.length).toBe(VENUES.length + 3);
    // 不含 <text>（圖中不放文字）、不含外部圖片
    expect(container.querySelector("svg text")).toBeNull();
    expect(container.querySelector("img")).toBeNull();
  });
});

describe("熱門課程卡", () => {
  it("4 張卡與 seed-demo 一致：教練、教室、時段、單堂價、名額上限；只有第一張是推薦卡", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    const sec = screen.getByRole("heading", { name: "熱門課程" }).closest("section")!;
    const cards = [...sec.querySelectorAll(":scope ul > li")].map((li) => li.textContent!);
    expect(cards).toHaveLength(4);
    const expected: [string, string, string, string][] = [
      ["晨間流動瑜伽", "王教練｜每週二、四 08:00–09:00 可單堂報名｜瑜伽教室", "NT$ 200／堂", "名額 15 人"],
      ["皮拉提斯核心訓練", "陳教練｜每週六 10:00–11:00 可單堂報名｜瑜伽教室", "NT$ 250／堂", "名額 12 人"],
      ["有氧舞蹈", "陳教練｜每週一、三 19:00–20:00 可單堂報名｜瑜伽教室", "NT$ 180／堂", "名額 20 人"],
      ["飛輪燃脂", "林教練｜每週一、三 19:30–20:30 可單堂報名｜飛輪教室", "NT$ 250／堂", "名額 20 人"],
    ];
    expected.forEach((parts, i) => parts.forEach((p) => expect(cards[i]).toContain(p)));
    expect(COURSES.filter((c) => c.featured).map((c) => c.name)).toEqual(["晨間流動瑜伽"]);
    expect(sec.textContent).not.toMatch(/剩 \d+ 名|開放報名/);
  });
});

describe("在場人數失敗", () => {
  it("取不到資料時顯示「更新失敗」，不影響其餘區塊", async () => {
    vi.mocked(api.GET).mockImplementation((async (path: string) => {
      if (path === "/api/v1/auth/me") return res(401);
      return { data: undefined, error: undefined, response: { status: 500, ok: false } };
    }) as never);
    renderHome();
    expect(await screen.findByText("更新失敗")).toBeTruthy();
    expect(screen.getByRole("heading", { name: "場館設施" })).toBeTruthy();
  });
});

const ALL = ["buy_ticket", "reserve", "enroll"];
const memberWith = (permissions: string[]): Me => ({ kind: "member", id: 1, role: null, permissions });
const staff: Me = { kind: "staff", id: 2, role: "front_desk", permissions: [] };
/** 只查 main 內，避免頁首導覽的「預約場地」「課程」連結混進來。 */
const inMain = () => within(screen.getByRole("main"));
const hrefOf = (name: RegExp) => inMain().getByRole("link", { name }).getAttribute("href");

describe("會員首頁", () => {
  it("有全部權限：場館與課程卡連到對應功能頁，且有帶去向的文字", async () => {
    mock(memberWith(ALL));
    renderHome();
    await screen.findByRole("heading", { name: "場館設施" });
    expect(hrefOf(/購買票券 →：健身房/)).toBe("/m/tickets");
    expect(hrefOf(/購買票券 →：泳池/)).toBe("/m/tickets");
    expect(hrefOf(/預約場地 →：羽球場（A／B）/)).toBe("/m/venues");
    expect(hrefOf(/預約場地 →：桌球室/)).toBe("/m/venues");
    expect(hrefOf(/查看課程 →：飛輪教室/)).toBe("/m/courses");
    expect(hrefOf(/查看課程 →：瑜伽教室/)).toBe("/m/courses");
    for (const c of COURSES) expect(hrefOf(new RegExp(`查看課程 →：${c.name}`))).toBe("/m/courses");
    expect(hrefOf(/^查看全部課程$/)).toBe("/m/courses");
  });

  it("由上而下為標題、在場人數、場館、課程、營業資訊；沒有主視覺、三步驟、註冊橫幅與註冊連結", async () => {
    mock(memberWith(ALL));
    const { container } = renderHome();
    await screen.findByRole("heading", { name: "場館設施" });
    expect(screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent)).toEqual(["現在人多嗎？", "場館設施", "熱門課程", "營業資訊"]);
    expect(screen.getByRole("heading", { level: 1, name: "運動中心整合管理系統" })).toBeTruthy();
    for (const t of ["免費註冊會員", "立即註冊", "三步驟", "準備好動起來了嗎？"]) expect(container.textContent).not.toContain(t);
    expect(screen.getByRole("main").querySelector('a[href="/register"]')).toBeNull();
    expect(container.querySelector("footer")).toBeNull();
    expect((await screen.findAllByText("18／60")).length).toBeGreaterThan(0);
  });

  it("缺少 buy_ticket：健身房、泳池卡顯示但不是連結，其餘照常", async () => {
    mock(memberWith(["reserve", "enroll"]));
    renderHome();
    await screen.findByRole("heading", { name: "場館設施" });
    expect(screen.getByRole("heading", { name: /^健身房/ })).toBeTruthy();
    expect(inMain().queryByRole("link", { name: /購買票券/ })).toBeNull();
    expect(hrefOf(/預約場地 →：桌球室/)).toBe("/m/venues");
    expect(hrefOf(/查看課程 →：晨間流動瑜伽/)).toBe("/m/courses");
  });

  it("缺少 reserve：羽球場卡不是連結", async () => {
    mock(memberWith(["buy_ticket", "enroll"]));
    renderHome();
    await screen.findByRole("heading", { name: "場館設施" });
    expect(screen.getByRole("heading", { name: /^羽球場/ })).toBeTruthy();
    expect(screen.getByRole("heading", { name: /^桌球室/ })).toBeTruthy();
    expect(inMain().queryByRole("link", { name: /預約場地/ })).toBeNull();
    expect(hrefOf(/購買票券 →：健身房/)).toBe("/m/tickets");
  });

  it("缺少 enroll：韻律教室與課程卡、「查看全部課程」都不是連結（也不連到註冊）", async () => {
    mock(memberWith(["buy_ticket", "reserve"]));
    const { container } = renderHome();
    await screen.findByRole("heading", { name: "熱門課程" });
    expect(screen.getByRole("heading", { name: COURSES[0].name })).toBeTruthy();
    expect(inMain().queryByRole("link", { name: /查看課程/ })).toBeNull();
    expect(inMain().queryByRole("link", { name: "查看全部課程" })).toBeNull();
    expect(screen.getByRole("main").querySelector('a[href="/m/courses"]')).toBeNull();
  });

  it("會員仍看得到在場人數；不出現後端狀態", async () => {
    mock(memberWith(ALL));
    const { container } = renderHome();
    expect(await screen.findByRole("heading", { name: "現在人多嗎？" })).toBeTruthy();
    for (const t of ["後端狀態", "資料庫"]) expect(container.textContent).not.toContain(t);
  });
});

describe("場館橫向滑動", () => {
  const venueList = () => screen.getByRole("heading", { name: "場館設施" }).closest("section")!.querySelector("ul")! as HTMLUListElement;
  const measure = (ul: HTMLUListElement, scrollLeft: number) => {
    Object.defineProperty(ul, "clientWidth", { configurable: true, value: 300 });
    Object.defineProperty(ul, "scrollWidth", { configurable: true, value: 1200 });
    ul.scrollLeft = scrollLeft;
    fireEvent.scroll(ul);
  };

  it("共 6 張場館卡（含桌球室、飛輪教室），名稱以資料庫 seed 為準，用 scroll-snap 排成一列", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    expect(VENUES.map((v) => v.name)).toEqual(["健身房", "泳池", "羽球場（A／B）", "桌球室", "瑜伽教室", "飛輪教室"]);
    expect(venueList().querySelectorAll(":scope > li")).toHaveLength(6);
    expect(venueList().className).toContain("snap-x");
    expect(venueList().className).toContain("overflow-x-auto");
    // CSS 的 scroll-behavior 會讓 scrollBy({behavior:"auto"}) 仍有動畫，reduced-motion 才不會失效
    expect(venueList().className).not.toContain("scroll-smooth");
    const text = document.body.textContent!;
    for (const bad of ["韻律教室", "溫水游泳池", "瑜珈"]) expect(text).not.toContain(bad);
    expect(screen.getByRole("heading", { level: 3, name: /^瑜伽教室/ })).toBeTruthy();
  });

  it("開放時間與容量對齊 seed；主視覺與營業資訊不再寫死「每日 06:00–22:00」", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    const meta = Object.fromEntries(VENUES.map((v) => [v.name, v.meta]));
    expect(meta["健身房"]).toBe("2F｜容納 60 人｜06:00–22:00");
    expect(meta["泳池"]).toBe("B1｜容納 40 人｜06:00–21:00");
    expect(meta["羽球場（A／B）"]).toContain("08:00–22:00");
    expect(meta["瑜伽教室"]).toContain("容納 20 人");
    expect(meta["飛輪教室"]).toContain("容納 20 人");
    expect(document.body.textContent).not.toContain("每日 06:00–22:00");
    expect(screen.getAllByText(/各場館開放時間不同/).length).toBeGreaterThanOrEqual(2);
  });

  it("上一個／下一個按鈕有名稱：在最左停用上一個、在最右停用下一個，點擊會捲動一張卡", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    const ul = venueList();
    const scrollBy = vi.fn();
    ul.scrollBy = scrollBy as never;
    const prev = screen.getByRole("button", { name: "上一個場館" }) as HTMLButtonElement;
    const next = screen.getByRole("button", { name: "下一個場館" }) as HTMLButtonElement;
    measure(ul, 0);
    expect(prev.disabled).toBe(true);
    expect(next.disabled).toBe(false);
    fireEvent.click(next);
    expect(scrollBy).toHaveBeenCalledTimes(1);
    expect(scrollBy.mock.calls[0][0].left).toBeGreaterThan(0);
    measure(ul, 450);
    expect(prev.disabled).toBe(false);
    expect(next.disabled).toBe(false);
    fireEvent.click(prev);
    expect(scrollBy.mock.calls[1][0].left).toBeLessThan(0);
    measure(ul, 900);
    expect(next.disabled).toBe(true);
    expect(prev.disabled).toBe(false);
  });

  it("有左內距時（p-2 的 snap 靜止位置 scrollLeft=8）上一個仍要停用；離開內距後才啟用", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    const ul = venueList();
    ul.style.paddingLeft = "8px"; // jsdom 不載 Tailwind，手動帶入 p-2 的內距
    const prev = screen.getByRole("button", { name: "上一個場館" }) as HTMLButtonElement;
    measure(ul, 8);
    expect(prev.disabled).toBe(true);
    measure(ul, 9);
    expect(prev.disabled).toBe(true);
    measure(ul, 10);
    expect(prev.disabled).toBe(false);
    measure(ul, 8);
    expect(prev.disabled).toBe(true);
  });

  it("按鈕捲動：偏好減少動態時用 auto（不做動畫），否則用 smooth", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    const ul = venueList();
    const scrollBy = vi.fn();
    ul.scrollBy = scrollBy as never;
    measure(ul, 0);
    const next = screen.getByRole("button", { name: "下一個場館" });
    const original = window.matchMedia;
    try {
      window.matchMedia = ((q: string) => ({ matches: q.includes("reduce"), media: q }) as MediaQueryList) as never;
      fireEvent.click(next);
      expect(scrollBy.mock.calls[0][0].behavior).toBe("auto");
      window.matchMedia = ((q: string) => ({ matches: false, media: q }) as MediaQueryList) as never;
      fireEvent.click(next);
      expect(scrollBy.mock.calls[1][0].behavior).toBe("smooth");
    } finally {
      window.matchMedia = original;
    }
  });

  it("訪客的場館卡（不是連結）可用 Tab 聚焦；會員有權限的卡由卡內連結聚焦", async () => {
    mock(null);
    renderHome();
    await screen.findByRole("heading", { level: 1 });
    for (const li of venueList().querySelectorAll(":scope > li")) expect(li.getAttribute("tabindex")).toBe("0");
    cleanup();
    vi.resetAllMocks();
    mock(memberWith(ALL));
    renderHome();
    await screen.findByRole("heading", { name: "場館設施" });
    await screen.findByRole("link", { name: /購買票券 →：健身房/ });
    for (const li of venueList().querySelectorAll(":scope > li")) {
      expect(li.getAttribute("tabindex")).toBeNull();
      expect(li.querySelector("a")).toBeTruthy();
    }
  });
});

describe("員工首頁", () => {
  it("只有標題與在場人數，沒有場館、課程、營業資訊", async () => {
    mock(staff);
    const { container } = renderHome();
    expect(await screen.findByRole("heading", { name: "現在人多嗎？" })).toBeTruthy();
    for (const t of ["場館設施", "熱門課程", "營業資訊", "免費註冊會員"]) expect(container.textContent).not.toContain(t);
    expect(screen.queryByRole("img")).toBeNull();
  });
});
