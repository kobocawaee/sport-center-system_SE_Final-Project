import { CalendarDays, ChevronDown, ClipboardList, Ellipsis, QrCode } from "lucide-react";
import type { ReactNode } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { cn } from "@/lib/utils";
import { useAuth } from "../auth/AuthProvider";
import { useMemberMe } from "../identity/useMemberMe";
import { OccupancyChip } from "../occupancy/OccupancyChip";
import { OccupancyStatusRegion } from "../occupancy/OccupancyStatusRegion";
import { useMemberTheme } from "./useMemberTheme";

/**
 * 【新增會員頁面時，須把入口加進會員殼】
 * 後續 Epic 新增會員頁面（首頁、預約場地、課程、購買票券、我的紀錄…）時，必須同步更新本檔：
 * - 桌面（≥1024px，`lg`）：頂部導覽列 `DESKTOP_LINKS`；
 * - 手機與平板（<1024px）：底部分頁（首頁／預約／QR／我的紀錄／更多）與「更多」清單 `MORE_LINKS`，QR 維持置中；
 * 項目順序依 EXPERIENCE.md「版面框架」：首頁｜預約場地｜課程｜購買票券｜我的紀錄｜通知｜QR｜帳號。
 * 目前只放已存在的頁面入口（預約場地、購買票券、我的紀錄、通知、QR）；手機底部分頁為 5 欄：首頁尚無頁面而留空（無文字、不可點，不佔 a11y 樹），QR 仍在正中央。通知入口為純文字，不含未讀徽章。
 */
const DESKTOP_LINKS = [
  { to: "/m/venues", label: "預約場地" },
  { to: "/m/courses", label: "課程" },
  { to: "/m/tickets", label: "購買票券" },
  { to: "/m/records", label: "我的紀錄" },
  { to: "/m/notifications", label: "通知" },
] as const;
const MORE_LINKS = [
  { to: "/m/courses", label: "課程" },
  { to: "/m/tickets", label: "購買票券" },
  { to: "/m/notifications", label: "通知" },
  { to: "/m/profile", label: "個人頁" },
  { to: "/change-password", label: "改密碼" },
] as const;

const focusRing = "outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2";

export function Logo() {
  return (
    <Link to="/" className={cn("flex items-center gap-2 rounded-md font-bold text-foreground no-underline", focusRing)}>
      <span className="grid size-8 place-items-center rounded-md bg-brand text-sm font-bold text-white" aria-hidden="true">
        運
      </span>
      <span className="whitespace-nowrap">運動中心</span>
    </Link>
  );
}

const skipLink = (
  <a
    href="#main"
    className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2 focus:text-foreground focus:ring-2 focus:ring-ring"
  >
    跳到主要內容
  </a>
);

function Main({ children, className }: { children: ReactNode; className?: string }) {
  return (
    <main
      id="main"
      tabIndex={-1}
      className={cn("mx-auto w-full max-w-content-member flex-1 px-4 py-6 outline-none sm:px-6", className)}
    >
      {children}
    </main>
  );
}

const desktopLink = ({ isActive }: { isActive: boolean }) =>
  cn(
    // 1024～1279px 項目間距縮小，避免頁首在 1024px 被擠成兩行（Epic 8 加「課程」後）
    "flex h-16 items-center border-b-4 border-transparent px-2 text-base text-foreground no-underline xl:px-3",
    focusRing,
    isActive && "border-member-primary font-bold",
  );

/** 會員殼：桌面頂部導覽列、手機底部分頁；頁面內容在 main 內。 */
export function MemberShell({ children }: { children: ReactNode }) {
  useMemberTheme();
  const { logout } = useAuth();
  const navigate = useNavigate();
  const { data: member } = useMemberMe(); // 與個人頁共用快取（G-12）
  const accountLabel = member ? `${member.name}（${member.member_no}）` : "會員";

  return (
    <div className="flex min-h-screen flex-col bg-background text-base leading-relaxed text-foreground">
      {skipLink}
      <OccupancyStatusRegion />
      <header className="border-b border-border bg-white">
        <div className="mx-auto flex h-16 w-full max-w-content-member items-center gap-2 px-4 sm:px-6">
          <Logo />
          {/* 在場人數：≥1024px 並列前 2 個場地＋「+N」，<1024px 只有「在場人數」按鈕 */}
          <OccupancyChip className="ml-auto whitespace-nowrap lg:ml-4" />
          {/* 桌面（≥1024px）頂部導覽列：Logo｜通知｜QR｜帳號選單 */}
          <nav aria-label="主選單" className="ml-auto hidden items-center gap-1 whitespace-nowrap lg:flex">
            {DESKTOP_LINKS.map((l) => (
              <NavLink key={l.to} to={l.to} className={desktopLink}>
                {l.label}
              </NavLink>
            ))}
            <NavLink to="/m/profile" className={desktopLink}>
              QR
            </NavLink>
            <DropdownMenu>
              <DropdownMenuTrigger
                className={cn(
                  "ml-2 flex min-h-11 min-w-0 cursor-pointer items-center gap-1 rounded-full border border-input bg-white px-4 text-base text-foreground",
                  focusRing,
                )}
                title={accountLabel}
              >
                {/* 1024～1279px 只顯示姓名（會員編號在 title 與個人頁），≥1280px 顯示「姓名（會員編號）」；過長時截斷，不把頁首撐開 */}
                {member ? (
                  <>
                    <span className="max-w-32 truncate xl:hidden">{member.name}</span>
                    <span className="hidden max-w-64 truncate xl:inline">{accountLabel}</span>
                  </>
                ) : (
                  <span>{accountLabel}</span>
                )}
                <ChevronDown className="size-4" aria-hidden="true" />
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-48">
                <DropdownMenuItem onSelect={() => navigate("/m/profile")}>個人頁</DropdownMenuItem>
                <DropdownMenuItem onSelect={() => navigate("/change-password")}>改密碼</DropdownMenuItem>
                <DropdownMenuSeparator />
                <DropdownMenuItem onSelect={() => void logout()}>登出</DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
          </nav>
        </div>
      </header>

      <Main className="pb-28 lg:pb-6">{children}</Main>

      {/* 手機與平板（<1024px）底部分頁：（首頁、預約待建，左側兩欄留空）QR（置中凸顯）、我的紀錄、更多 */}
      <nav
        aria-label="手機主選單"
        className="fixed inset-x-0 bottom-0 z-30 grid h-16 grid-cols-5 items-center border-t border-border bg-white lg:hidden"
      >
        <span aria-hidden="true" />
        <NavLink
          to="/m/venues"
          className={({ isActive }) =>
            cn("flex h-full flex-col items-center justify-center text-sm text-ink-muted no-underline", focusRing, isActive && "font-bold text-member-primary")
          }
        >
          <CalendarDays className="size-6" aria-hidden="true" />
          <span>預約</span>
        </NavLink>
        <NavLink
          to="/m/profile"
          className={({ isActive }) =>
            cn("flex flex-col items-center justify-center text-sm text-ink-muted no-underline", focusRing, isActive && "font-bold text-member-primary")
          }
        >
          <span className="-mt-7 grid size-14 place-items-center rounded-full bg-member-primary text-member-primary-foreground shadow-md">
            <QrCode className="size-7" aria-hidden="true" />
          </span>
          <span>QR</span>
        </NavLink>
        <NavLink
          to="/m/records"
          className={({ isActive }) =>
            cn("flex h-full flex-col items-center justify-center text-sm text-ink-muted no-underline", focusRing, isActive && "font-bold text-member-primary")
          }
        >
          <ClipboardList className="size-6" aria-hidden="true" />
          <span>我的紀錄</span>
        </NavLink>
        <DropdownMenu>
          <DropdownMenuTrigger className={cn("flex h-full cursor-pointer flex-col items-center justify-center border-0 bg-transparent text-sm text-ink-muted", focusRing)}>
            <Ellipsis className="size-6" aria-hidden="true" />
            <span>更多</span>
          </DropdownMenuTrigger>
          <DropdownMenuContent side="top" align="end" className="w-48">
            {MORE_LINKS.map((l) => (
              <DropdownMenuItem key={l.to} onSelect={() => navigate(l.to)}>
                {l.label}
              </DropdownMenuItem>
            ))}
            <DropdownMenuSeparator />
            <DropdownMenuItem onSelect={() => void logout()}>登出</DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </nav>
    </div>
  );
}

/** 身分確認中（/auth/me 載入中）的中性頁首：只有 Logo，不含登入／註冊，確認後才換成對應的殼。 */
export function PendingShell({ children }: { children: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-background text-base leading-relaxed text-foreground">
      <header className="border-b border-border bg-white">
        <div className="mx-auto flex h-16 w-full max-w-content-member items-center px-4 sm:px-6">
          <Logo />
        </div>
      </header>
      <Main>{children}</Main>
    </div>
  );
}

/** 訪客頁首：Logo＋「登入」「註冊」。 */
export function GuestShell({ children }: { children: ReactNode }) {
  useMemberTheme();
  return (
    <div className="flex min-h-screen flex-col bg-background text-base leading-relaxed text-foreground">
      {skipLink}
      <header className="border-b border-border bg-white">
        <div className="mx-auto flex h-16 w-full max-w-content-member items-center gap-2 px-4 sm:px-6">
          <Logo />
          <nav aria-label="訪客選單" className="ml-auto flex items-center gap-2">
            <Link to="/login" className={cn("flex min-h-11 items-center rounded-full px-4 text-foreground underline", focusRing)}>
              登入
            </Link>
            <Link
              to="/register"
              className={cn("flex min-h-11 items-center rounded-full bg-primary px-5 font-medium text-primary-foreground no-underline hover:bg-primary-hover", focusRing)}
            >
              註冊
            </Link>
          </nav>
        </div>
      </header>
      <Main>{children}</Main>
    </div>
  );
}
