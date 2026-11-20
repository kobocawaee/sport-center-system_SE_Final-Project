import { useEffect, useRef, useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import { useAuth } from "../auth/AuthProvider";
import { Can } from "../auth/RequireAuth";
import { OccupancyChip } from "../occupancy/OccupancyChip";
import { OccupancyStatusRegion } from "../occupancy/OccupancyStatusRegion";
import { roleLabel } from "../../shared/roles";

const navLink =
  "flex min-h-9 items-center rounded-md px-3 text-sm text-sidebar-foreground no-underline outline-none " +
  "hover:bg-sidebar-active hover:text-sidebar-active-foreground focus-visible:ring-2 focus-visible:ring-sidebar-ring";

/**
 * 員工殼（EXPERIENCE.md）：左側欄＋頂部細列。只放已存在的功能：會員查詢（maintain_member）、場地點交（venue_checkin）、刷卡入場／離場（entry_scan）、櫃台售票（sell_ticket）、營運儀表板（view_dashboard）、付款查詢（view_all_payments）、違規撤銷（revoke_violation）、場地維護（manage_venue）、價格設定（manage_price）、規則參數（manage_rule_params）、員工帳號（manage_staff）、改密碼、登出；
 * 尚未建立的頁面不放連結。員工頁路由前綴一律 `/s/`。
 */
export function StaffShell({ children }: { children: ReactNode }) {
  const { me, logout } = useAuth();
  const [menuOpen, setMenuOpen] = useState(false);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!menuOpen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setMenuOpen(false);
    const onClick = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) setMenuOpen(false);
    };
    document.addEventListener("keydown", onKey);
    document.addEventListener("mousedown", onClick);
    return () => {
      document.removeEventListener("keydown", onKey);
      document.removeEventListener("mousedown", onClick);
    };
  }, [menuOpen]);

  return (
    <div data-theme="staff" className="flex min-h-screen flex-col bg-background text-sm leading-normal text-foreground lg:flex-row">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-white focus:px-3 focus:py-2 focus:text-foreground focus:ring-2 focus:ring-ring"
      >
        跳到主要內容
      </a>
      <OccupancyStatusRegion />
      <aside className="w-full shrink-0 bg-sidebar p-3 text-sidebar-foreground lg:w-60">
        <div className="mb-4 flex items-center gap-2 px-1">
          <span className="grid size-8 place-items-center rounded-md bg-primary text-sm font-bold text-primary-foreground" aria-hidden="true">
            運
          </span>
          <span className="font-bold">運動中心</span>
        </div>
        <nav aria-label="主選單">
          <ul className="m-0 flex list-none flex-col gap-1 p-0">
            <Can permission="view_dashboard">
              <li>
                <NavLink to="/s/dashboard" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  營運儀表板
                </NavLink>
              </li>
            </Can>
            <Can permission="maintain_member">
              <li>
                <NavLink to="/s/members" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  會員查詢
                </NavLink>
              </li>
            </Can>
            <Can permission="review_category">
              <li>
                <NavLink to="/s/category-review" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  身分別審核
                </NavLink>
              </li>
            </Can>
            <Can permission="venue_checkin">
              <li>
                <NavLink to="/s/checkin" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  場地點交
                </NavLink>
              </li>
            </Can>
            <Can permission="entry_scan">
              <li>
                <NavLink to="/s/entry" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  刷卡入場／離場
                </NavLink>
              </li>
            </Can>
            <Can permission="sell_ticket">
              <li>
                <NavLink to="/s/tickets" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  櫃台售票
                </NavLink>
              </li>
            </Can>
            <Can permission="view_all_payments">
              <li>
                <NavLink to="/s/payments" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  付款查詢
                </NavLink>
              </li>
            </Can>
            <Can permission="revoke_violation">
              <li>
                <NavLink to="/s/violations" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  違規撤銷
                </NavLink>
              </li>
            </Can>
            <Can permission="manage_venue">
              <li>
                <NavLink to="/s/venues" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  場地維護
                </NavLink>
              </li>
            </Can>
            <Can permission="manage_price">
              <li>
                <NavLink to="/s/pricing" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  價格設定
                </NavLink>
              </li>
            </Can>
            <Can permission="manage_ticket_type">
              <li>
                <NavLink to="/s/ticket-types" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  票種設定
                </NavLink>
              </li>
            </Can>
            <Can permission="manage_rule_params">
              <li>
                <NavLink to="/s/rule-params" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  規則參數
                </NavLink>
              </li>
            </Can>
            <Can permission="manage_course">
              <li>
                <NavLink to="/s/courses" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  課程設定
                </NavLink>
              </li>
            </Can>
            <Can permission="view_own_schedule">
              <li>
                <NavLink to="/s/schedule" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  我的課表
                </NavLink>
              </li>
            </Can>
            <Can permission="manage_staff">
              <li>
                <NavLink to="/s/staff" className={({ isActive }) => cn(navLink, isActive && "bg-sidebar-active font-bold text-sidebar-active-foreground underline")}>
                  員工帳號
                </NavLink>
              </li>
            </Can>
          </ul>
        </nav>
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex min-h-12 flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-border bg-white px-4 py-1 md:px-6">
          {/* 在場人數（與會員殼同一個響應式元件）：≥1024px 並列前 2 個＋「+N」，<1024px 只有按鈕開 Sheet */}
          <OccupancyChip />
          <div className="ml-auto flex items-center gap-3">
            <span>{roleLabel(me?.role)}</span>
            <div ref={menuRef} className="relative">
              <Button variant="outline" size="sm" aria-expanded={menuOpen} aria-controls="account-menu" onClick={() => setMenuOpen((o) => !o)}>
                帳號
              </Button>
              {menuOpen && (
                <ul
                  id="account-menu"
                  className="absolute right-0 z-40 mt-1 flex w-36 list-none flex-col gap-1 rounded-md border border-border bg-white p-1 shadow-md"
                >
                  <li>
                    <NavLink to="/change-password" onClick={() => setMenuOpen(false)} className="flex min-h-9 items-center rounded-md px-3 text-foreground no-underline hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring">
                      改密碼
                    </NavLink>
                  </li>
                  <li>
                    <button
                      type="button"
                      className="flex min-h-9 w-full cursor-pointer items-center rounded-md border-0 bg-transparent px-3 text-left text-sm text-foreground hover:bg-accent focus-visible:ring-2 focus-visible:ring-ring"
                      onClick={() => void logout()}
                    >
                      登出
                    </button>
                  </li>
                </ul>
              )}
            </div>
          </div>
        </header>
        <main id="main" tabIndex={-1} className="mx-auto w-full max-w-[1280px] flex-1 p-4 outline-none md:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
