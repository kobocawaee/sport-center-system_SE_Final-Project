import type { IllustrationProps } from "./types";

/** 主視覺：泳池水道、羽球場線、跑者剪影與太陽。有意義的圖，帶 role="img" 與中文 aria-label。換成真實照片時改這個檔。 */
export function HeroIllustration({ className }: IllustrationProps) {
  return (
    <svg viewBox="0 0 400 300" role="img" aria-label="運動中心意象圖：泳池水道、羽球場與正在跑步的人" className={className}>
      <rect width="400" height="300" rx="24" className="fill-info-tint" />
      <circle cx="318" cy="70" r="38" className="fill-member-accent" />
      {/* 球場線 */}
      <g className="stroke-white" strokeWidth="4" fill="none">
        <rect x="24" y="150" width="170" height="110" rx="4" />
        <path d="M109 150v110M24 205h170" />
      </g>
      {/* 泳池水道 */}
      <rect x="214" y="150" width="162" height="110" rx="12" className="fill-brand" />
      <g className="stroke-white" strokeWidth="4" strokeLinecap="round" fill="none">
        <path d="M222 178h146M222 205h146M222 232h146" strokeDasharray="14 10" />
      </g>
      {/* 跑者剪影 */}
      <g className="fill-foreground">
        <circle cx="262" cy="86" r="14" />
        <path d="M250 106l24 4 14 26-12 6-10-16-8 22 20 24-8 8-26-26 4-28-14 4-4-12z" />
        <path d="M244 160l-18 34-14-6 20-40z" />
      </g>
      <rect x="236" y="104" width="30" height="40" rx="12" className="fill-member-primary" transform="rotate(-12 251 124)" />
    </svg>
  );
}
