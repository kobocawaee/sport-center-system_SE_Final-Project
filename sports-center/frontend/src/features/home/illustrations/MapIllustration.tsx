import type { IllustrationProps } from "./types";

/** 營業資訊的簡化地圖示意：街道線條＋地標圖釘（非真實地圖）。有意義的圖，帶 role="img" 與中文 aria-label。 */
export function MapIllustration({ className }: IllustrationProps) {
  return (
    <svg viewBox="0 0 400 260" role="img" aria-label="運動中心位置示意圖（非真實地圖）" className={className}>
      <rect width="400" height="260" rx="16" className="fill-info-tint" />
      <rect x="40" y="30" width="90" height="60" rx="6" className="fill-white" />
      <rect x="230" y="30" width="130" height="60" rx="6" className="fill-white" />
      <rect x="40" y="150" width="90" height="80" rx="6" className="fill-white" />
      <rect x="230" y="150" width="60" height="80" rx="6" className="fill-brand" opacity="0.35" />
      <g className="stroke-white" strokeWidth="14" strokeLinecap="round" fill="none">
        <path d="M0 120h400M180 0v260" />
      </g>
      <path d="M0 120h400M180 0v260" className="stroke-foreground" strokeWidth="2" strokeDasharray="10 10" opacity="0.4" fill="none" />
      {/* 地標圖釘 */}
      <ellipse cx="300" cy="134" rx="16" ry="4" className="fill-foreground" opacity="0.25" />
      <path d="M300 128c-20-26-30-40-30-56a30 30 0 0 1 60 0c0 16-10 30-30 56z" className="fill-member-primary" />
      <circle cx="300" cy="72" r="11" className="fill-white" />
    </svg>
  );
}
