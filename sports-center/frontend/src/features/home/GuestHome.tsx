import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";
import { HomeOccupancy } from "./HomeOccupancy";
import { BANNER, BUSINESS, COURSES, COURSES_SECTION, HERO, STEPS, STEPS_SECTION, VENUES, VENUES_SECTION } from "./homeContent";
import { HeroIllustration, MapIllustration } from "./illustrations";

const focusRing = "outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2";
const btn = "inline-flex min-h-11 items-center justify-center rounded-full border-2 px-6 font-bold no-underline";
const btnPrimary = cn(btn, "border-transparent bg-primary text-primary-foreground hover:bg-primary-hover", focusRing);
const btnGhost = cn(btn, "border-primary bg-white text-primary hover:bg-member-background", focusRing);
const sectionCls = "py-8 sm:py-12";
const h2 = "m-0 mb-1 text-2xl font-extrabold";
const sub = "mb-6 mt-0 text-muted-foreground";
const card = "rounded-lg border border-border bg-white";

/** 訪客首頁（未登入）：主視覺、在場人數、場館、課程、三步驟、營業資訊、註冊橫幅、頁尾。內容在 homeContent.ts。 */
export function GuestHome() {
  return (
    <div className="mx-auto w-full">
      {/* 主視覺 */}
      <section className="grid items-center gap-8 pb-8 pt-4 sm:pt-8 md:grid-cols-[1.1fr_0.9fr] md:gap-10">
        <div>
          <span className="inline-block rounded-full bg-member-accent px-3 py-1 text-sm font-bold text-member-accent-foreground">{HERO.eyebrow}</span>
          <h1 className="mb-3 mt-4 text-display-member sm:text-5xl sm:leading-[1.15]">
            {HERO.titleLines[0]}
            <br />
            {HERO.titleLines[1]}
          </h1>
          <p className="mb-7 mt-0 text-lg text-muted-foreground">{HERO.intro}</p>
          <div className="flex flex-wrap gap-3">
            <Link to="/register" className={btnPrimary}>
              免費註冊會員
            </Link>
            <a href={`#${VENUES_SECTION.id}`} className={btnGhost}>
              看看場館
            </a>
          </div>
        </div>
        <HeroIllustration className="h-auto w-full max-w-full rounded-xl" />
      </section>

      <HomeOccupancy className={sectionCls} />

      {/* 場館 */}
      <section id={VENUES_SECTION.id} aria-labelledby="venue-heading" className={cn(sectionCls, "scroll-mt-4")}>
        <h2 id="venue-heading" className={h2}>{VENUES_SECTION.title}</h2>
        <p className={sub}>{VENUES_SECTION.sub}</p>
        <ul className="m-0 grid list-none grid-cols-1 gap-4 p-0 min-[640px]:grid-cols-2 lg:grid-cols-4">
          {VENUES.map(({ name, mode, meta, desc, Art }) => (
            <li key={name} className={cn(card, "overflow-hidden")}>
              <Art className="block aspect-[16/10] h-auto w-full" />
              <div className="p-4">
                <h3 className="m-0 mb-1 text-lg font-bold">
                  {name}
                  <span className="ml-1.5 rounded-full bg-neutral-tint px-2 py-0.5 align-middle text-xs font-bold text-neutral-on-tint">{mode}</span>
                </h3>
                <p className="mb-2 mt-0 text-sm text-ink-muted">{meta}</p>
                <p className="m-0 text-[0.9375rem] text-muted-foreground">{desc}</p>
              </div>
            </li>
          ))}
        </ul>
      </section>

      {/* 課程（訪客一律導向註冊） */}
      <section aria-labelledby="course-heading" className={sectionCls}>
        <div className="flex flex-wrap items-end justify-between gap-4">
          <div>
            <h2 id="course-heading" className={h2}>{COURSES_SECTION.title}</h2>
            <p className={sub}>{COURSES_SECTION.sub}</p>
          </div>
          <Link to="/register" className={cn(btnGhost, "mb-6")}>
            {COURSES_SECTION.allLabel}
          </Link>
        </div>
        <ul className="m-0 grid list-none grid-cols-1 gap-4 p-0 min-[640px]:grid-cols-2 lg:grid-cols-3">
          {COURSES.map((c) => (
            <li
              key={c.name}
              className={cn(
                "relative flex flex-col gap-2 rounded-xl border p-5 focus-within:ring-2 focus-within:ring-ring focus-within:ring-offset-2",
                c.featured ? "border-foreground bg-foreground text-white" : "border-border bg-white",
              )}
            >
              <span className={cn("text-sm font-bold", c.featured ? "text-member-accent" : "text-primary")}>{c.kind}</span>
              <h3 className="m-0 text-xl font-bold">
                <Link to="/register" className="text-inherit no-underline outline-none after:absolute after:inset-0 after:rounded-xl after:content-['']">
                  {c.name}
                </Link>
              </h3>
              <span className={cn("text-sm", c.featured ? "text-slate-300" : "text-ink-muted")}>{c.who}</span>
              <p className={cn("m-0 flex-1 text-[0.9375rem]", c.featured ? "text-slate-300" : "text-muted-foreground")}>{c.desc}</p>
              <div className="mt-2 flex items-center justify-between">
                <span className="font-number text-[1.375rem] font-bold">{c.price}</span>
                <span className={cn("text-sm", c.featured ? "text-slate-300" : "text-ink-muted")}>{c.seats}</span>
              </div>
            </li>
          ))}
        </ul>
      </section>

      {/* 三步驟 */}
      <section aria-labelledby="step-heading" className={sectionCls}>
        <h2 id="step-heading" className={h2}>{STEPS_SECTION.title}</h2>
        <p className={sub}>{STEPS_SECTION.sub}</p>
        <ol className="m-0 grid list-none grid-cols-1 gap-4 p-0 min-[640px]:grid-cols-3">
          {STEPS.map(({ title, desc, Icon }, i) => (
            <li key={title} className={cn(card, "p-6")}>
              <div className="mb-3 flex items-center gap-3">
                <span className="grid size-10 place-items-center rounded-full bg-member-accent font-number text-lg font-extrabold text-member-accent-foreground">{i + 1}</span>
                <Icon className="size-10" />
              </div>
              <h3 className="m-0 mb-1 text-lg font-bold">{title}</h3>
              <p className="m-0 text-[0.9375rem] text-muted-foreground">{desc}</p>
            </li>
          ))}
        </ol>
      </section>

      {/* 營業資訊 */}
      <section aria-labelledby="info-heading" className={sectionCls}>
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

      {/* 註冊橫幅 */}
      <section className={sectionCls}>
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl bg-primary p-6 text-primary-foreground sm:p-8">
          <div>
            <h2 className="m-0 mb-1 text-2xl font-extrabold">{BANNER.title}</h2>
            <p className="m-0 text-orange-100">{BANNER.desc}</p>
          </div>
          <Link to="/register" className={cn(btn, "border-transparent bg-white text-primary no-underline hover:bg-member-background", focusRing)}>
            {BANNER.cta}
          </Link>
        </div>
      </section>

      <footer className="mt-4 flex flex-wrap justify-between gap-2 border-t border-border py-6 text-sm text-ink-muted">
        <span>© 2026 運動中心整合管理系統</span>
        <span>{BUSINESS.phone}｜{BUSINESS.address}</span>
      </footer>
    </div>
  );
}
