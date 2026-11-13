import { useLayoutEffect } from "react";

/**
 * 會員主題：把 data-theme="member" 設在 <html>，使掛在 body 的 Portal（Dialog、Select、DropdownMenu）也吃到主題。
 * 會員殼、訪客頁首與登入／註冊頁掛載時呼叫；卸載時還原，不影響員工殼（員工殼自帶 data-theme="staff"）。
 */
export function useMemberTheme() {
  useLayoutEffect(() => {
    // 首次繪製前就套用，避免先以員工主題閃一下
    const root = document.documentElement;
    const previous = root.getAttribute("data-theme");
    root.setAttribute("data-theme", "member");
    return () => {
      if (previous === null) root.removeAttribute("data-theme");
      else root.setAttribute("data-theme", previous);
    };
  }, []);
}
