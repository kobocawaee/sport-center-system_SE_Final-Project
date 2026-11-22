import type { IllustrationProps } from "./types";

/** 桌球室：球桌、球網與球拍。純裝飾。 */
export function TableTennisIllustration({ className }: IllustrationProps) {
  return (
    <svg viewBox="0 0 320 200" aria-hidden="true" focusable="false" className={className}>
      <rect width="320" height="200" className="fill-brand" />
      {/* 球桌 */}
      <path d="M50 110h220l22 40H28z" className="fill-white" />
      <path d="M160 110v40" className="stroke-foreground" strokeWidth="3" />
      <path d="M44 100h232v10H44z" className="fill-foreground" />
      <path d="M60 150v28M260 150v28" className="stroke-white" strokeWidth="6" />
      {/* 球拍與球 */}
      <g transform="rotate(-25 80 60)">
        <circle cx="80" cy="50" r="26" className="fill-member-primary" />
        <rect x="75" y="74" width="10" height="30" rx="4" className="fill-member-accent" />
      </g>
      <circle cx="220" cy="62" r="10" className="fill-member-accent" />
    </svg>
  );
}
