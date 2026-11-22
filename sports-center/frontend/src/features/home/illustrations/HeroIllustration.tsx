import type { IllustrationProps } from "./types";

/**
 * 主視覺：跑者踩在跑道上（地面線 y=250），左有羽球網、右有泳池水道、上有太陽。
 * 人物用粗線條畫四肢，保持比例；左腳（支撐腳）落在地面線上、另一腳向後抬起。
 * 有意義的圖，帶 role="img" 與中文 aria-label。換成真實照片時改這個檔。
 */
export function HeroIllustration({ className }: IllustrationProps) {
  return (
    <svg viewBox="0 0 400 300" role="img" aria-label="運動中心意象圖：跑道上正在跑步的人，旁邊有羽球網與游泳池水道" className={className}>
      <rect width="400" height="300" rx="24" className="fill-info-tint" />
      <circle cx="330" cy="62" r="34" className="fill-member-accent" />

      {/* 右：泳池（站在地面線上） */}
      <rect x="290" y="168" width="94" height="82" rx="8" className="fill-brand" />
      <g className="stroke-white" strokeWidth="3" strokeLinecap="round" fill="none">
        <path d="M298 192h78M298 212h78M298 232h78" strokeDasharray="10 8" />
      </g>

      {/* 左：羽球網 */}
      <g className="stroke-foreground" strokeLinecap="round" fill="none">
        <path d="M30 250V176M130 250V176" strokeWidth="5" />
        <path d="M30 182h100" strokeWidth="3" />
        <path d="M30 196h100M30 210h100M44 182v28M62 182v28M80 182v28M98 182v28M116 182v28" strokeWidth="1.5" opacity="0.5" />
      </g>

      {/* 跑道：頂緣即地面線 */}
      <rect x="0" y="250" width="400" height="50" className="fill-member-primary" />
      <path d="M0 250h400" className="stroke-foreground" strokeWidth="3" />
      <path d="M16 276h368" className="stroke-white" strokeWidth="3" strokeLinecap="round" strokeDasharray="22 14" />

      {/* 人物影子與跑者 */}
      <ellipse cx="228" cy="254" rx="30" ry="5" className="fill-foreground" opacity="0.25" />
      <g fill="none" strokeLinecap="round" strokeLinejoin="round">
        {/* 後側手臂 */}
        <path d="M242 126l-22 12 -12 22" className="stroke-foreground" strokeWidth="9" />
        {/* 後腳（抬起向後） */}
        <path d="M224 172l-16 28 -34 8" className="stroke-foreground" strokeWidth="12" />
        {/* 支撐腳：大腿向前、小腿落地 */}
        <path d="M224 172l30 22 -6 52" className="stroke-foreground" strokeWidth="12" />
        {/* 軀幹（微前傾） */}
        <path d="M246 118l-22 54" className="stroke-member-primary" strokeWidth="26" />
        {/* 前側手臂 */}
        <path d="M244 126l26 12 10 -20" className="stroke-foreground" strokeWidth="9" />
      </g>
      {/* 頭 */}
      <circle cx="256" cy="94" r="15" className="fill-foreground" />
      {/* 鞋：落在地面線上 */}
      <path d="M240 248h22a4 4 0 0 1 0 2h-24z" className="fill-member-accent stroke-member-accent" strokeWidth="6" strokeLinejoin="round" />
      <circle cx="171" cy="208" r="7" className="fill-member-accent" />
    </svg>
  );
}
