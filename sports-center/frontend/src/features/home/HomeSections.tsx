import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";
import { useAuth } from "../auth/AuthProvider";
import { can } from "../auth/permissions";
import { ROUTE_PERMISSION } from "../auth/routeAccess";
import { BUSINESS, COURSES, COURSES_SECTION, VENUES, VENUES_SECTION, type MemberHref } from "./homeContent";
import { MapIllustration } from "./illustrations";

export const focusRing = "outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2";
export const btn = "inline-flex min-h-11 items-center justify-center rounded-full border-2 px-6 font-bold no-underline";
export const btnGhost = cn(btn, "border-primary bg-white text-primary hover:bg-member-background", focusRing);
export const sectionCls = "py-8 sm:py-12";
export const h2 = "m-0 mb-1 text-2xl font-extrabold";
export const sub = "mb-6 mt-0 text-muted-foreground";
export const card = "rounded-lg border border-border bg-white";

/** 整張卡可點的連結（::after 撐滿卡片）。文字帶去向，另以 sr-only 補卡片名稱，讀屏時分得出是哪一張。 */
function StretchLink({ to, cta, name, light }: { to: string; cta: string; name: string; light?: boolean }) {
  return (
    <Link
      to={to}
      className={cn(
        "mt-1 inline-flex min-h-11 items-center text-sm font-bold no-underline outline-none after:absolute after:inset-0 after:content-['']",
        light ? "text-member-accent" : "text-primary",
      )}
    >
      {cta}
      <span className="sr-only">：{name}</span>
    </Link>
  );
}

/** 會員有該頁權限才給連結（權限鍵讀 ROUTE_PERMISSION）；訪客與無權限者回 null，卡片只顯示不可點。 */
function useMemberLink() {
  const { me } = useAuth();
  const isMember = me?.kind === "member";
  return { isGuest: !me, isMember, canGo: (href: MemberHref) => isMember && can(me, ROUTE_PERMISSION[href]) };
}

const arrowBtn = cn(
  "hidden size-11 items-center justify-center rounded-full border-2 border-primary bg-white text-lg font-bold text-primary md:inline-flex",
  "enabled:cursor-pointer enabled:hover:bg-member-background disabled:cursor-not-allowed disabled:border-border disabled:text-ink-muted/50",
  focusRing,
);

/** 場館設施：橫向滑動（scroll-snap）；桌面有上一個／下一個按鈕，手機用手指滑。訪客不可點；會員依權限連到購票／預約／課程頁。 */
export function VenuesSection({ className }: { className?: string }) {
  const { canGo } = useMemberLink();
  const listRef = useRef<HTMLUListElement>(null);
  const [edge, setEdge] = useState({ start: true, end: false });
  const update = useCallback(() => {
    const el = listRef.current;
    if (!el) return;
    // 起點要算上左內距：snap-start 的卡靜止時 scrollLeft 等於內距（p-2 → 8），不是 0
    const padLeft = parseFloat(getComputedStyle(el).paddingLeft) || 0;
    setEdge({ start: el.scrollLeft <= padLeft + 1, end: el.scrollLeft + el.clientWidth >= el.scrollWidth - 1 });
  }, []);
  useEffect(() => {
    update();
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, [update]);
  function go(dir: 1 | -1) {
    const el = listRef.current;
    if (!el) return;
    const first = el.firstElementChild as HTMLElement | null;
    const step = (first?.offsetWidth || el.clientWidth) + 16;
    const reduce = typeof window.matchMedia === "function" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.scrollBy?.({ left: dir * step, behavior: reduce ? "auto" : "smooth" });
  }
  return (
    <section id={VENUES_SECTION.id} aria-labelledby="venue-heading" className={cn(sectionCls, "scroll-mt-4", className)}>
      <div className="flex items-end justify-between gap-4">
        <div>
          <h2 id="venue-heading" className={h2}>{VENUES_SECTION.title}</h2>
          <p className={sub}>{VENUES_SECTION.sub}</p>
        </div>
        <div className="mb-6 flex gap-2">
          <button type="button" aria-label="上一個場館" disabled={edge.start} onClick={() => go(-1)} className={arrowBtn}>
            <span aria-hidden="true">←</span>
          </button>
          <button type="button" aria-label="下一個場館" disabled={edge.end} onClick={() => go(1)} className={arrowBtn}>
            <span aria-hidden="true">→</span>
          </button>
        </div>
      </div>
      <ul
        ref={listRef}
        onScroll={update}
        className="m-0 flex min-w-0 list-none snap-x snap-mandatory scroll-px-2 gap-4 overflow-x-auto p-2 pb-3"
      >
        {VENUES.map(({ name, mode, meta, desc, Art, memberHref, memberCta }) => {
          const linked = canGo(memberHref);
          return (
            <li
              key={name}
              // 不是連結的卡也要能用 Tab 到（鍵盤使用者靠聚焦把卡捲進畫面）
              tabIndex={linked ? undefined : 0}
              className={cn(
                card,
                "relative w-[78%] shrink-0 snap-start overflow-hidden min-[640px]:w-[calc(50%-0.5rem)] lg:w-[calc(25%-0.75rem)]",
                "focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2",
              )}
            >
              <Art className="block aspect-[16/10] h-auto w-full" />
              <div className="p-4">
                <h3 className="m-0 mb-1 text-lg font-bold">
                  {name}
                  <span className="ml-1.5 rounded-full bg-neutral-tint px-2 py-0.5 align-middle text-xs font-bold text-neutral-on-tint">{mode}</span>
                </h3>
                <p className="mb-2 mt-0 text-sm text-ink-muted">{meta}</p>
                <p className="m-0 text-[0.9375rem] text-muted-foreground">{desc}</p>
                {linked && <StretchLink to={memberHref} cta={memberCta} name={name} />}
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** 熱門課程：訪客一律導向 /register；會員有 enroll 才連到 /m/courses，否則只顯示。 */
export function CoursesSection({ className }: { className?: string }) {
  const { isGuest, canGo } = useMemberLink();
  const allTo = isGuest ? "/register" : canGo(COURSES_SECTION.memberHref) ? COURSES_SECTION.memberHref : null;
  return (
    <section aria-labelledby="course-heading" className={cn(sectionCls, className)}>
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 id="course-heading" className={h2}>{COURSES_SECTION.title}</h2>
          <p className={sub}>{COURSES_SECTION.sub}</p>
        </div>
        {allTo && (
          <Link to={allTo} className={cn(btnGhost, "mb-6")}>
            {COURSES_SECTION.allLabel}
          </Link>
        )}
      </div>
      <ul className="m-0 grid list-none grid-cols-1 gap-4 p-0 min-[640px]:grid-cols-2 lg:grid-cols-3">
        {COURSES.map((c) => {
          const memberLinked = canGo(c.memberHref);
          return (
            <li
              key={c.name}
              className={cn(
                "relative flex flex-col gap-2 rounded-xl border p-5 focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2",
                c.featured ? "border-foreground bg-foreground text-white" : "border-border bg-white",
              )}
            >
              <span className={cn("text-sm font-bold", c.featured ? "text-member-accent" : "text-primary")}>{c.kind}</span>
              <h3 className="m-0 text-xl font-bold">
                {isGuest ? (
                  <Link to="/register" className="text-inherit no-underline outline-none after:absolute after:inset-0 after:rounded-xl after:content-['']">
                    {c.name}
                  </Link>
                ) : (
                  c.name
                )}
              </h3>
              <span className={cn("text-sm", c.featured ? "text-slate-300" : "text-ink-muted")}>{c.who}</span>
              <p className={cn("m-0 flex-1 text-[0.9375rem]", c.featured ? "text-slate-300" : "text-muted-foreground")}>{c.desc}</p>
              <div className="mt-2 flex items-center justify-between">
                <span className="font-number text-[1.375rem] font-bold">{c.price}</span>
                <span className={cn("text-sm", c.featured ? "text-slate-300" : "text-ink-muted")}>{c.seats}</span>
              </div>
              {memberLinked && <StretchLink to={c.memberHref} cta={COURSES_SECTION.memberCta} name={c.name} light={c.featured} />}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** 營業資訊（訪客與會員共用）。 */
export function BusinessSection({ className }: { className?: string }) {
  return (
    <section aria-labelledby="info-heading" className={cn(sectionCls, className)}>
      <h2 id="info-heading" className={h2}>{BUSINESS.title}</h2>
      <p className={sub}>{BUSINESS.sub}</p>
      <div className="grid grid-cols-1 gap-4 min-[640px]:grid-cols-2">
        <div className={cn(card, "p-6")}>
          <dl className="m-0 grid grid-cols-[auto_1fr] gap-x-5 gap-y-2">
            {BUSINESS.rows.map(([k, v]) => (
              <div key={k} className="contents">
                <dt className="font-bold">{k}</dt>
                <dd className="m-0 text-muted-foreground [overflow-wrap:anywhere]">{v}</dd>
              </div>
            ))}
          </dl>
        </div>
        <MapIllustration className="h-auto w-full max-w-full rounded-lg border border-border" />
      </div>
    </section>
  );
}
