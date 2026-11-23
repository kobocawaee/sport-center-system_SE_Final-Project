import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";
import { HomeOccupancy } from "./HomeOccupancy";
import { BusinessSection, CoursesSection, VenuesSection, btn, btnGhost, card, focusRing, h2, sectionCls, sub } from "./HomeSections";
import { BANNER, BUSINESS, HERO, STEPS, STEPS_SECTION, VENUES_SECTION } from "./homeContent";
import { HeroIllustration } from "./illustrations";

const btnPrimary = cn(btn, "border-transparent bg-primary text-primary-foreground hover:bg-primary-hover", focusRing);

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

      <VenuesSection />

      <CoursesSection />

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

      <BusinessSection />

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
